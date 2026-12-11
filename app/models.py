"""SQLAlchemy records and validated request/response contracts."""
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def now():
    return int(time.time())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    password: Mapped[str]
    role: Mapped[str]


class LoginSession(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int]


class Module(Base):
    __tablename__ = "modules"
    id: Mapped[int] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    language: Mapped[str]
    origin: Mapped[str]
    location: Mapped[str]
    code: Mapped[str] = mapped_column(Text)
    commits: Mapped[list] = mapped_column(JSON)
    symbols: Mapped[dict] = mapped_column(JSON)
    created: Mapped[int] = mapped_column(default=now)


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"), index=True)
    start: Mapped[int]
    end: Mapped[int]
    label: Mapped[str]
    vector: Mapped[bytes] = mapped_column(LargeBinary)


class Answer(Base):
    __tablename__ = "answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    result: Mapped[dict] = mapped_column(JSON)
    created: Mapped[int] = mapped_column(default=now)


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (UniqueConstraint("answer_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    vote: Mapped[int]
    notes: Mapped[str] = mapped_column(Text)
    created: Mapped[int] = mapped_column(default=now)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str]
    event: Mapped[str]
    detail: Mapped[str]
    created: Mapped[int] = mapped_column(default=now)


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=256)


class ImportRequest(Input):
    source: Literal["github", "local"]
    repository: str = Field(default="", max_length=160)
    ref: str = Field(default="HEAD", max_length=160)
    path: str = Field(min_length=1, max_length=500)


class Question(Input):
    module_id: int = Field(gt=0)
    question: str = Field(min_length=1, max_length=1600)
    previous_id: int | None = Field(default=None, gt=0)


class Rating(Input):
    vote: Literal[-1, 1]
    notes: str = Field(default="", max_length=1500)


class Analysis(Input):
    purpose: str = Field(min_length=1, max_length=2500)
    flow: list[str] = Field(min_length=1, max_length=10)
    dependencies: str = Field(min_length=1, max_length=2500)
    self_evaluation: int = Field(ge=0, le=100)
