"""Bounded structural analysis, not a compiler. Preserve source line positions."""
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from ..config import MAX_BYTES

LANGUAGES = {".cbl": "COBOL", ".cob": "COBOL", ".sql": "PL/SQL",
             ".pls": "PL/SQL", ".pkb": "PL/SQL", ".java": "Java"}
IDENT = r"[A-Za-z_$#][\w$#-]*"
OBJECT = rf"{IDENT}(?:\.{IDENT})?"
TABLE = rf"\b(?:FROM|JOIN|UPDATE(?!\s+OF\b)|INSERT\s+INTO|MERGE\s+INTO|DELETE\s+FROM)\s+({OBJECT})"
BOUNDARIES = {
    "COBOL": re.compile(r"^\s*((?:[\w-]+\s+)?(?:DIVISION|SECTION)|[\w-]+)\.\s*$", re.I),
    "PL/SQL": re.compile(r"^\s*((?:CREATE\s+(?:OR\s+REPLACE\s+)?)?(?:PROCEDURE|FUNCTION|PACKAGE(?:\s+BODY)?|TRIGGER|CURSOR)\s+[\w.$#]+|EXCEPTION\b|BEGIN\b|FOR\s+\w+\s+IN\b|(?:INSERT\s+INTO|UPDATE|MERGE\s+INTO)\s+[\w.$#]+)", re.I),
    "Java": re.compile(r"^\s*((?:(?:public|private|protected|static|final|abstract|synchronized)\s+)*(?:(?:class|interface|enum)\s+[\w$]+|[\w$<>\[\].]+\s+[\w$]+(?=\s*\()))|^\s*}?\s*(catch|finally)\b")
}
TOKEN = re.compile(r"[A-Za-z_$][\w$-]*|\d+(?:\.\d+)?|[^\s]")


class SourceError(ValueError):
    """A safe message for a malformed source or unsupported path."""


@dataclass(frozen=True)
class Block:
    start: int
    end: int
    label: str
    text: str


def language_for(name):
    if (not name or len(name) > 200 or any(ord(c) < 32 for c in name)
            or "\\" in name or "/" in name or ":" in name):
        raise SourceError("Use a plain file name of at most 200 characters.")
    lang = LANGUAGES.get(PurePosixPath(name).suffix.lower())
    if not lang:
        raise SourceError("Supported files are .cbl, .cob, .sql, .pls, .pkb and .java.")
    return lang


def normalize(raw, lang):
    if len(raw) > MAX_BYTES:
        raise SourceError("Files must be 512 KiB or smaller.")
    try:
        code = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        raise SourceError("Convert the source to UTF-8 before importing.") from None
    if not code.strip() or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", code):
        raise SourceError("This file is empty or contains binary data.")
    lines = [line.expandtabs(4).rstrip() for line in code.split("\n")]
    if max(map(len, lines)) > 4000 or len(lines) > 16000:
        raise SourceError("Split the file into smaller units or shorten lines over 4,000 characters.")
    if lang == "COBOL":
        lines = [re.sub(r"^\d{6}(?=[ */D-])", "      ", line) for line in lines]
    code = "\n".join(lines).rstrip()
    clean = without_comments(code, lang)
    probe = re.sub(r"""'(?:''|\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*" """.strip(), "", clean)
    if lang == "Java":
        if not re.search(r"\b(class|interface|enum|record)\s+[\w$]+", probe) or "{" not in probe:
            raise SourceError("Expected a Java class, interface or enum declaration.")
        depth = 0
        for char in probe:
            depth += (char == "{") - (char == "}")
            if depth < 0:
                break
        if depth:
            raise SourceError("Unbalanced Java braces. Check the uploaded compilation unit.")
    elif lang == "COBOL":
        if not re.search(r"\bPROCEDURE\s+DIVISION\b", probe, re.I):
            raise SourceError("Expected a COBOL PROCEDURE DIVISION.")
    elif not re.search(r"\b(BEGIN|DECLARE|CREATE|SELECT|UPDATE|DELETE|INSERT|MERGE|ALTER|DROP|WITH)\b", probe, re.I):
        raise SourceError("No SQL statement or PL/SQL block was found.")
    elif (re.search(r"\bBEGIN\b", probe, re.I)
          and not re.search(r"\bEND(?:\s+[\w.$#]+)?\s*;", probe, re.I)):
        raise SourceError("Expected END; or a named END after BEGIN.")
    if lang != "COBOL" and probe.count("(") != probe.count(")"):
        raise SourceError("Unbalanced parentheses. Check the source syntax.")
    return code


def without_comments(text, lang):
    if lang == "COBOL":
        return re.sub(r"(?m)^.{6}[*/].*$|\*>.*$", "", text)
    comment = r"//[^\n]*" if lang == "Java" else r"--[^\n]*"
    pat = r"""'(?:''|\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|/\*[\s\S]*?\*/|""" + comment
    return re.sub(pat, lambda m: m[0] if m[0][0] in "'\"" else "\n" * m[0].count("\n"), text)


def chunks(code, lang):
    lines = code.split("\n")
    start, label, tokens, chars = 1, "Entry", 0, 0
    for n, line in enumerate(lines, 1):
        match = BOUNDARIES[lang].match(line)
        heading = next((s for s in match.groups() if s), "") if match else ""
        if lang == "COBOL" and heading.upper() in {"GOBACK", "END-IF", "END-READ", "STOP", "EXIT", "END-PERFORM"}:
            heading = ""
        count = len(TOKEN.findall(line))
        if n > start and ((heading and tokens >= 12) or tokens + count > 320
                          or chars + len(line) > 2200 or n - start >= 40):
            if tokens:
                yield Block(start, n - 1, label, "\n".join(lines[start - 1:n - 1]))
            start, tokens, chars = n, 0, 0
        if heading and (start == n or label == "Entry" or tokens < 12):
            label = heading[:90]
        tokens += count
        chars += len(line) + 1
    if tokens:
        yield Block(start, len(lines), label, "\n".join(lines[start - 1:]))


def symbols(code, lang):
    clean = without_comments(code, lang)

    def scan(pattern):
        return list(dict.fromkeys(re.findall(pattern, clean, re.I | re.M)))[:40]

    result = dict(defines=[], calls=[], reads=[], writes=[], libraries=[], performs=[])
    if lang == "COBOL":
        result.update(defines=scan(r"\bPROGRAM-ID\.\s+([\w-]+)"),
                      calls=scan(r"""\bCALL\s+['"]?([\w-]+)"""),
                      performs=scan(r"(?<![\w-])PERFORM\s+(?!(?:UNTIL|VARYING|WITH|TIMES)\b)([\w-]+)"),
                      libraries=scan(r"""\bCOPY\s+['"]?([\w-]+)"""),
                      reads=scan(r"(?<![\w-])READ\s+([\w-]+)"), writes=scan(r"(?<![\w-])WRITE\s+([\w-]+)"))
    else:
        result.update(reads=scan(rf"\b(?:FROM|JOIN)\s+({OBJECT})"),
                      writes=scan(rf"\b(?:UPDATE(?!\s+OF\b)|INSERT\s+INTO|MERGE\s+INTO|DELETE\s+FROM)\s+({OBJECT})"),
                      calls=scan(rf"\b(?:call|exec(?:ute)?)\s+({OBJECT})"))
        if lang == "Java":
            result.update(defines=scan(r"\b(?:class|enum|interface)\s+([\w$]+)"),
                          libraries=scan(r"^\s*import\s+([\w.$*]+)"))
            result["calls"] += scan(r"\bnew\s+([A-Z][\w$]+)\s*\(")
        else:
            result.update(defines=scan(rf"\b(?:PROCEDURE|FUNCTION|PACKAGE(?:\s+BODY)?|TRIGGER)\s+({OBJECT})"),
                          libraries=scan(r"\bCURSOR\s+([\w$#]+)"))
            result["calls"] += scan(rf"^\s*(?!VALUES\b)({OBJECT})\s*\([^;]*\)\s*;")
    return result
