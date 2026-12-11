"""One ephemeral pseudonym dictionary per request, shared by all its evidence."""
import re

from ..config import settings
from .code_parser import TABLE, without_comments

SECRET = re.compile(
    r"""(?ix)\b((?:db[_-]|aws[_-]|app[_-])?(?:password|passwd|pwd|secret|api[ _-]?key|"""
    r"""secret[ _-]?access[ _-]?key|access[ _-]?token|auth[ _-]?token|token|username|user[ _-]?id)|"""
    r"""(?:client|customer|tenant|account|employee|cust)[ _-]?(?:id|name|code|secret|number)|"""
    r"""email|ssn|phone|full[ _-]?name|first[ _-]?name|last[ _-]?name)\b"""
    r"""(\s*(?::=|=>|[:=]|\bis\b|\bvalue\b)\s*)(?:"[^"\n]*"|'[^'\n]*'|[^\s,;)}]+)"""
)
LITERALS = re.compile(r"""'(?:''|\\.|[^'\\\n])*(?:'|\\?$)|"(?:\\.|[^"\\\n])*(?:"|\\?$)""", re.M)
PATTERNS = [
    ("KEY", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"),
    ("URL", r"(?i)\b(?:jdbc:|(?:https?|postgres(?:ql)?|mysql|ssh|ftp)://)[^\s'\"<>]+"),
    ("EMAIL", r"(?i)[\w.%+-]+@[\w.-]+\.[a-z]{2,}"),
    ("IP", r"(?<!\w)(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?!\w)"),
    ("IP", r"(?i)(?<!\w)(?:[a-f\d]{0,4}:){2,7}[a-f\d]{0,4}(?!\w)"),
    ("TOKEN", r"(?i)\b(?:bearer\s+[^\s,;]+|(?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{8,}|eyJ[\w.-]{15,})"),
    ("IDENTIFIER", r"(?i)\b(?:client|customer|tenant|account|employee|cust|acct)(?:[_-](?!(?:id|name|file|record|number)\b)[a-z\d_-]{3,}|\d{3,})\b"),
    ("PHONE", r"(?<!\w)\+?\d[\d ().-]{7,}\d(?!\w)"),
]


class Scrubber:
    def __init__(self):
        self.labels = {}

    def alias(self, category, value):
        key = (category, value.casefold())
        if key not in self.labels:
            self.labels[key] = f"<{category}_{len(self.labels) + 1}>"
        return self.labels[key]

    def mask(self, text, language=None):
        if language:
            text = without_comments(text, language)
            if language == "COBOL":
                text = re.sub(r"(?im)^.*?\b(?:AUTHOR|INSTALLATION|SECURITY)\..*$", "", text)
        for term in sorted(settings.terms, key=len, reverse=True):
            text = re.sub(re.escape(term), lambda m: self.alias("PRIVATE", m[0]), text, flags=re.I)
        text = SECRET.sub(lambda m: m[1] + m[2] + self.alias("SECRET", m[0]), text)
        text = re.sub(r"(?i)\b(?:customer|client|tenant|account)[ _-](?:id|code|number)\s+[\w-]+",
                      lambda m: self.alias("IDENTIFIER", m[0]), text)
        for category, pattern in PATTERNS:
            text = re.sub(pattern, lambda m: self.alias(category, m[0]), text)
        text = re.sub(r"(?i)\b(?:identified\s+by|authorization\s*:)\s*[^\s,;]+",
                      lambda m: self.alias("SECRET", m[0]), text)
        text = LITERALS.sub(lambda m: self.alias("LITERAL", m[0]), text)
        text = re.sub(TABLE, lambda m: m[0][:-len(m[1])] + self.alias("TABLE", m[1]), text, flags=re.I)
        text = re.sub(r"(?i)\b(?:table|schema|view|truncate|sequence|references|into)\s+([\w$#.]+)",
                      lambda m: m[0][:-len(m[1])] + self.alias("OBJECT", m[1]), text)
        text = re.sub(r"(?i)\b[a-z_$][\w$#]*\.[a-z_$][\w$#]*(?:\.[\w$#]+)*",
                      lambda m: self.alias("QUALIFIED", m[0]), text)
        # Numeric business rules, balances and identifiers also leave as aliases.
        text = re.sub(r"(?<![\w])(?:\d+(?:\.\d+)?|\.\d+)(?![\w])",
                      lambda m: self.alias("NUMBER", m[0]), text)
        return text
