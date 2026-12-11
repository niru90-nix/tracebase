"""Structured JSON, progressive NDJSON status events, per-user history and feedback."""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert

from ..auth import require
from ..config import ADMIN, ENGINEER, settings
from ..database import Session, audit, database
from ..models import Answer, Feedback, Question, Rating, now
from ..services.ai_agent import ModelError, analyze
from .code_routes import find_module

router = APIRouter(prefix="/api")
asker = require(ADMIN, ENGINEER)


def serialize(answer, rating=None):
    return {"id": answer.id, "question": answer.question, "created": answer.created,
            "module_id": answer.module_id, **answer.result,
            "feedback": {"vote": rating.vote, "notes": rating.notes} if rating else None}


def generate(body, uid, username):
    with Session() as db:
        module = find_module(db, body.module_id)
        previous = ""
        if body.previous_id:
            prior = db.get(Answer, body.previous_id)
            if not prior or (prior.user_id, prior.module_id) != (uid, module.id):
                raise HTTPException(404, "Previous answer not found for this module.")
            previous = prior.question
        notes = db.scalars(select(Feedback).join(Answer).where(
            Feedback.user_id == uid, Answer.module_id == module.id, Feedback.notes != ""
        ).order_by(Feedback.created.desc()).limit(3)).all()
        result = analyze(db, module, body.question, previous, notes)
        answer = Answer(user_id=uid, module_id=module.id, question=body.question, result=result)
        db.add(answer)
        audit(db, username, "Analyzed module", f"#{module.id} · {settings.provider}")
        db.commit()
        return serialize(answer)


@router.post("/chat")
def chat(body: Question, stream: bool = False, user=Depends(asker)):
    uid, username = user.id, user.name
    if not stream:
        return generate(body, uid, username)

    def events():
        def event(kind, value):
            return json.dumps({"type": kind, "data": value}) + "\n"
        yield event("status", "Retrieving related code…")
        try:
            if settings.provider != "offline":
                yield event("status", "Preparing masked context and requesting analysis…")
            result = generate(body, uid, username)
            yield event("answer", result)
        except (HTTPException, ModelError) as exc:
            yield event("error", exc.detail if isinstance(exc, HTTPException) else str(exc))
        except Exception:
            yield event("error", "Analysis failed. Retry the request.")

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"X-Accel-Buffering": "no"})


@router.get("/history/{module_id}")
def history(module_id: int, user=Depends(asker), db=Depends(database)):
    rows = db.execute(select(Answer, Feedback).outerjoin(
        Feedback, Feedback.answer_id == Answer.id).where(
            Answer.user_id == user.id, Answer.module_id == module_id
        ).order_by(Answer.id.desc()).limit(30))
    return [serialize(answer, feedback) for answer, feedback in rows]


@router.post("/feedback/{answer_id}")
def rate(answer_id: int, body: Rating, user=Depends(asker), db=Depends(database)):
    answer = db.get(Answer, answer_id)
    if not answer or answer.user_id != user.id:
        raise HTTPException(404, "Answer not found.")
    values = dict(answer_id=answer.id, user_id=user.id, vote=body.vote,
                  notes=body.notes, created=now())
    db.execute(insert(Feedback).values(**values).on_conflict_do_update(
        index_elements=["answer_id", "user_id"], set_=values))
    audit(db, user.name, "Rated answer", f"#{answer.id} · {body.vote:+d}")
    db.commit()
    return {"vote": body.vote, "notes": body.notes}
