"""Local code embeddings, immutable snapshots and cross-module retrieval."""
import hashlib
import re
from collections import Counter
from threading import RLock

import faiss
import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import defer

from ..models import Chunk, Module
from .code_parser import SourceError, chunks, language_for, normalize, symbols

DIM = 1536
LOCK = RLock()
_STOP = set("the this that for from as and with what does how can you explain about is "
            "on to it in if an of are here these me do a by or module code file".split())
_INTENTS = {
    "failure": ("error exception rollback raise catch finally status failed invalid "
                "senderror handle errors failure throws"),
    "dependency": ("dependencies dependency downstream uses call copy import from join "
                   "perform preparecall writes reads impact tables external calls"),
    "flow": ("flow control logic main procedure begin loop perform until read if else "
             "return cursor dopost execute steps process"),
    "calculation": ("calculate computation calculate pay tax gross net overtime hours "
                    "amount total sum paid rate compute rounding rules business"),
    "transaction": ("transaction commit rollback savepoint setautocommit lock update insert"),
}


def terms(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9]*", text.lower())
            if len(w) > 1 and w not in _STOP]


def embedding(text, query=False):
    """Positive feature hashing with sublinear term weights and shared intent features."""
    tokens = terms(text)
    features = Counter(tokens)
    for key, words in _INTENTS.items():
        hits = sum(features[w] for w in set(words.split()))
        if hits:
            features["intent:" + key] = min(hits * (5 if query else 2), 18)
    v = np.zeros(DIM, dtype=np.float32)
    for item, count in features.items():
        h = int.from_bytes(hashlib.blake2s(item.encode(), digest_size=4).digest(), "little")
        v[h % DIM] += (1 + np.log(count)) * (1.8 if item.startswith("intent:") else 1)
    return v / max(float(np.linalg.norm(v)), 1e-9)


def ingest(db, name, raw, origin, location="", commits=None):
    lang = language_for(name)
    code = normalize(raw, lang)
    revision = commits[0]["sha"] if commits else ""
    signature = hashlib.sha256("\0".join([origin, location, name, revision, code]).encode()).hexdigest()
    with LOCK:
        existing = db.scalar(select(Module).where(Module.fingerprint == signature))
        if existing:
            return existing
        blocks = list(chunks(code, lang))
        if not blocks or len(blocks) > 800:
            raise SourceError("Expected between 1 and 800 code sections. Split large modules.")
        module = Module(name=name, language=lang, origin=origin, location=location or name,
                        code=code, commits=commits or [], symbols=symbols(code, lang),
                        fingerprint=signature)
        db.add(module)
        db.flush()
        for block in blocks:
            vector = embedding(f"{name} {block.label} {block.text}")
            db.add(Chunk(module_id=module.id, start=block.start, end=block.end,
                         label=block.label, vector=vector.tobytes()))
        db.commit()
        return module


class VectorIndex:
    """Rebuild from SQLite only when append-only chunk IDs change."""
    def __init__(self):
        self.last = None

    def search(self, db, vector):
        with LOCK:
            latest = db.scalar(select(func.max(Chunk.id)))
            if self.last != latest:
                rows = db.scalars(select(Chunk).order_by(Chunk.id)).all()
                self.entries = [(r.module_id, r.start, r.end, r.label) for r in rows]
                self.index = faiss.IndexFlatIP(DIM)
                self.index.add(np.stack([np.frombuffer(r.vector, np.float32) for r in rows]))
                self.last = latest
            distances, ids = self.index.search(vector[None, :], len(self.entries))
            return [(float(score), *self.entries[i]) for score, i in zip(distances[0], ids[0])]


index = VectorIndex()


def links(a, b):
    """Compare declared/called units and shared SQL objects without guessing direction."""
    def names(m, *keys):
        return {s.lower().split(".")[-1] for k in keys for s in m.symbols[k]}
    forward = names(a, "calls", "libraries") & names(b, "defines")
    reverse = names(b, "calls", "libraries") & names(a, "defines")
    shared = names(a, "reads", "writes") & names(b, "reads", "writes")
    return forward, reverse, shared


def retrieve(db, selected, question):
    metadata = db.scalars(select(Module).options(defer(Module.code))).all()
    modules = {m.id: m for m in metadata}
    ranked = index.search(db, embedding(question, query=True))
    own = [x for x in ranked if x[1] == selected.id]
    chosen = own[:3]
    related = []
    # Prefer a declaration/call boundary or shared table over lexical similarity alone.
    for m in metadata:
        if m.id == selected.id:
            continue
        forward, reverse, shared = links(selected, m)
        if not (forward or reverse or shared):
            continue
        candidates = [x for x in ranked if x[1] == m.id]
        lines = m.code.split("\n")
        def priority(hit):
            text = "\n".join(lines[hit[2]-1:hit[3]]).lower()
            declaration = any(re.search(
                r"(?:procedure|function|package|class|program-id\.)\s+(?:[\w$#]+\.)?"
                + re.escape(sym) + r"\b", text) for sym in forward)
            return (hit[0] + 1.3 * declaration + 1.1 * any(sym in text for sym in reverse)
                    + .45 * any(sym in text for sym in shared))
        best = max(candidates, key=priority)
        if forward:
            why = "Calls " + ", ".join(sorted(forward))
        elif reverse:
            why = "Called by " + m.name
        else:
            why = "Shared data: " + ", ".join(sorted(shared))
        related.append((priority(best), best, why))
    related.sort(key=lambda item: -item[0])
    chosen += [x[1] for x in related[:2]]
    why = {x[1][1]: x[2] for x in related}
    refs = []
    for score, mid, start, end, label in chosen:
        m = modules[mid]
        refs.append({"module_id": mid, "name": m.name, "language": m.language,
                     "start": start, "end": end, "label": label,
                     "similarity": round(max(0, min(score, 1)), 4),
                     "relation": why.get(mid, ""), "commit": m.commits[0]["sha"] if m.commits else None})
    return refs, modules
