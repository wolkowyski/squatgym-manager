"""Database engine, session factory and the FastAPI dependency that provides a session."""
from collections.abc import Iterator
from datetime import date, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


# With the time zone of the gym in the connection, func.date() and date_trunc() cut the days where the gym does, and
# the times read from the database print as local ones. The server usually runs in UTC.
engine = create_engine(get_settings().database_url, pool_pre_ping=True,
                       connect_args={'options': f'-c timezone={get_settings().timezone}'})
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
