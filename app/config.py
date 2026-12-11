"""Configuration is read once, before constructing the database or ASGI app."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", interpolate=False)
MAX_BYTES = 512 * 1024
ADMIN, ENGINEER, VIEWER = "Admin", "Maintenance_Engineer", "Read_Only_Viewer"
COOKIE = "tracebase_session"
DEMO_USERS = (
    ("engineer", "Engineer-demo1!", ENGINEER),
    ("viewer", "Viewer-demo1!", VIEWER),
    ("admin", "Admin-demo1!", ADMIN),
)


def flag(key, default=False):
    return os.getenv(key, str(default)).strip().lower() in ("yes", "true", "1")


class Settings:
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    demo = flag("DEMO_MODE", True)
    secure = flag("COOKIE_SECURE")
    session_ttl = int(os.getenv("SESSION_HOURS", "8")) * 3600
    secret = os.getenv("SECRET_KEY") or (secrets.token_urlsafe(48) if demo else "")
    data = (ROOT / (os.getenv("DATA_DIR") or "data")).resolve()
    provider = os.getenv("LLM_PROVIDER", "offline").lower()
    timeout = float(os.getenv("LLM_TIMEOUT", "35"))
    github_token = os.getenv("GITHUB_TOKEN", "")
    repo = os.getenv("LOCAL_REPO_PATH", "")
    terms = tuple(t.strip() for t in os.getenv("PRIVATE_TERMS", "").split(",") if t.strip())

    def accounts(self):
        if self.demo:
            return DEMO_USERS
        users = [(name, os.getenv(name.upper() + "_PASSWORD", ""), role)
                 for name, _, role in DEMO_USERS]
        if any(len(p) < 12 or p in {u[1] for u in DEMO_USERS} for _, p, _ in users):
            raise RuntimeError("Set all three non-demo passwords (12+ characters each).")
        return users

    def validate(self):
        if self.demo and self.host not in ("127.0.0.1", "localhost"):
            raise RuntimeError("Demo accounts require a loopback HOST.")
        if len(self.secret) < 32 or not 0 < self.session_ttl <= 604800:
            raise RuntimeError("Set a strong SECRET_KEY and SESSION_HOURS between 1 and 168.")
        if self.provider not in ("offline", "openai", "azure", "ollama"):
            raise RuntimeError("LLM_PROVIDER must be offline, openai, azure or ollama.")
        if not 1 <= self.timeout <= 180:
            raise RuntimeError("LLM_TIMEOUT must be between 1 and 180 seconds.")
        required = {"openai": ["OPENAI_API_KEY"],
                    "azure": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT",
                              "AZURE_OPENAI_DEPLOYMENT"]}
        for key in required.get(self.provider, []):
            if not os.getenv(key):
                raise RuntimeError(f"Missing {key} for {self.provider}.")
        self.accounts()


settings = Settings()
