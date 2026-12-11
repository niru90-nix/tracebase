"""SQLite is the durable source of truth, including FAISS input vectors."""
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from .config import settings
from .models import Audit, Base

engine = create_engine(
    URL.create("sqlite", database=str(settings.data / "workspace.sqlite3")),
    connect_args={"check_same_thread": False, "timeout": 12},
)
Session = sessionmaker(bind=engine, expire_on_commit=False)


@event.listens_for(engine, "connect")
def configure(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=12000")


def initialize():
    settings.data.mkdir(parents=True, exist_ok=True)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    Base.metadata.create_all(engine)


def database():
    with Session() as db:
        yield db


def audit(db, actor, event, detail=""):
    db.add(Audit(actor=actor, event=event, detail=detail[:200]))
