"""Opaque, revocable sessions. No bearer token or password is stored in the browser JS."""
import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, select

from .config import COOKIE, settings
from .database import database
from .models import LoginSession, User, now


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    value = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                           n=2**14, r=8, p=1, dklen=32)
    return salt + ":" + value.hex()


def verifies(password, encoded):
    return hmac.compare_digest(password_hash(password, encoded.split(":")[0]), encoded)


def digest(token):
    return hmac.new(settings.secret.encode(), token.encode(), "sha256").hexdigest()


def new_session(db, user):
    token = secrets.token_urlsafe(40)
    db.execute(delete(LoginSession).where(LoginSession.expires <= now()))
    db.add(LoginSession(digest=digest(token), user_id=user.id,
                        expires=now() + settings.session_ttl))
    return token


def identify(request, db):
    token = request.cookies.get(COOKIE)
    if token:
        return db.scalar(select(User).join(LoginSession).where(
            LoginSession.digest == digest(token), LoginSession.expires > now()))
    return None


def current(request: Request, db=Depends(database)):
    user = identify(request, db)
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


def require(*roles):
    def check(user=Depends(current)):
        if user.role not in roles:
            raise HTTPException(403, "Your role cannot perform this action.")
        return user
    return check
