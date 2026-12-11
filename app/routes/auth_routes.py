"""Account bootstrap, authentication and limited admin audit inspection."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select

from ..auth import current, digest, new_session, password_hash, require, verifies
from ..config import ADMIN, COOKIE, settings
from ..database import audit, database
from ..models import Answer, Audit, Feedback, Login, LoginSession, Module, User

router = APIRouter(prefix="/api")
DUMMY = password_hash("unused")


def seed_users(db):
    # Reconcile configuration on startup so leaving demo mode really retires its credentials.
    for name, password, role in settings.accounts():
        user = db.scalar(select(User).where(User.name == name))
        if not user:
            db.add(User(name=name, password=password_hash(password), role=role))
        elif not verifies(password, user.password) or user.role != role:
            user.password, user.role = password_hash(password), role
            db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()


@router.post("/login")
def login(body: Login, response: Response, db=Depends(database)):
    user = db.scalar(select(User).where(User.name == body.username.strip().lower()))
    valid = verifies(body.password, user.password if user else DUMMY)
    if not user or not valid:
        audit(db, "anonymous", "Rejected sign-in")
        db.commit()
        raise HTTPException(401, "Incorrect username or password.")
    token = new_session(db, user)
    audit(db, user.name, "Signed in")
    db.commit()
    response.set_cookie(COOKIE, token, max_age=settings.session_ttl,
                        httponly=True, secure=settings.secure, samesite="strict", path="/")
    return {"name": user.name, "role": user.role}


@router.post("/logout")
def logout(request: Request, response: Response, user=Depends(current), db=Depends(database)):
    db.execute(delete(LoginSession).where(
        LoginSession.digest == digest(request.cookies[COOKIE])))
    audit(db, user.name, "Signed out")
    db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/admin")
def review(user=Depends(require(ADMIN)), db=Depends(database)):
    events = db.scalars(select(Audit).order_by(Audit.id.desc()).limit(80))
    ratings = db.execute(select(Feedback, User.name, Module.name, Answer.question)
                         .join(Answer, Answer.id == Feedback.answer_id)
                         .join(Module, Module.id == Answer.module_id)
                         .join(User, User.id == Feedback.user_id)
                         .order_by(Feedback.created.desc()).limit(50))
    return {"events": [{"actor": e.actor, "event": e.event, "detail": e.detail,
                        "created": e.created} for e in events],
            "ratings": [{"actor": name, "file": file, "vote": row.vote,
                         "notes": row.notes, "question": question}
                        for row, name, file, question in ratings]}
