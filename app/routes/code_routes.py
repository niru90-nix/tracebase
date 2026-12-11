"""Shared, append-only source snapshots. Original files are never written or executed."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from sqlalchemy import select
from sqlalchemy.orm import defer

from ..auth import current, require
from ..config import ADMIN, ENGINEER, MAX_BYTES, ROOT
from ..database import audit, database
from ..models import ImportRequest, Module
from ..services import git_connector
from ..services.rag_engine import ingest

router = APIRouter(prefix="/api/modules")


def seed_samples(db):
    for name in ("payroll_calc.cbl", "order_reconcile.sql", "LegacyBillingServlet.java"):
        path = ROOT / "sample_legacy_code" / name
        ingest(db, name, path.read_bytes(), "sample")


def summary(m):
    return {"id": m.id, "name": m.name, "language": m.language, "origin": m.origin,
            "location": m.location, "created": m.created, "digest": m.fingerprint[:8]}


def find_module(db, module_id):
    module = db.get(Module, module_id)
    if not module:
        raise HTTPException(404, "Module not found.")
    return module


@router.get("")
def listing(user=Depends(current), db=Depends(database)):
    modules = db.scalars(select(Module).options(defer(Module.code)).order_by(Module.id))
    return [summary(m) for m in modules]


@router.get("/{module_id}")
def view(module_id: int, user=Depends(current), db=Depends(database)):
    m = find_module(db, module_id)
    alias = {"COBOL": "cobol", "PL/SQL": "sql", "Java": "java"}[m.language]
    lexer = get_lexer_by_name(alias, stripnl=False, ensurenl=False)
    # Pygments escapes all source characters. Only this field is rendered as HTML.
    rendered = highlight(m.code, lexer, HtmlFormatter(nowrap=True)).rstrip("\n")
    audit(db, user.name, "Viewed module", f"#{m.id}")
    db.commit()
    return {**summary(m), "code": m.code, "highlighted": rendered, "commits": m.commits}


@router.post("/upload")
def upload(file: UploadFile, user=Depends(require(ADMIN, ENGINEER)), db=Depends(database)):
    raw = file.file.read(MAX_BYTES + 1)
    module = ingest(db, file.filename or "", raw, "upload")
    audit(db, user.name, "Uploaded snapshot", f"#{module.id}")
    db.commit()
    return summary(module)


@router.post("/repository")
def import_file(body: ImportRequest, user=Depends(require(ADMIN)), db=Depends(database)):
    name, raw, location, commits = git_connector.fetch(body)
    module = ingest(db, name, raw, body.source, location, commits)
    audit(db, user.name, "Imported " + body.source, f"#{module.id}")
    db.commit()
    return summary(module)
