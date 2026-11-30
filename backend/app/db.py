"""Database engine, session factory and the FastAPI dependency that provides a session."""
from collections.abc import Iterator
from datetime import date, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def now() -> datetime:
    """Current time in the gym's time zone (aware)."""
    return datetime.now(get_settings().tz)


def today() -> date:
    return now().date()
