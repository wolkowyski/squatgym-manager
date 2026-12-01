"""Application settings, read from environment variables (or a .env file)."""
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    database_url: str = 'postgresql+psycopg://squatgym:squatgym@localhost:5433/squatgym'
    jwt_secret: str = 'solo-para-desarrollo-cambiar-en-produccion'
    jwt_minutes: int = 60 * 10  # a working shift
    timezone: str = 'America/Argentina/Buenos_Aires'
    # Day of the month when the fee of that month is due.
    fee_due_day: int = 10
    # How many days before expiration a fee or a medical certificate counts as "about to expire".
    warning_days: int = 7
    # Days after a missed due date during which a debtor can still come in (account "Deudora"
    # in the 2026 design). After them the account becomes "Restringida" and the entry is blocked.
    # 0 keeps the 2025 requirement (RSW 2.1.2): any overdue fee blocks the entry.
    debt_grace_days: int = 0
    cors_origins: list[str] = ['http://localhost:5173']
    # Folder with the built frontend (served by FastAPI in production).
    frontend_dist: str = '../frontend/dist'
    demo_mode: bool = True

    @field_validator('database_url')
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        # Hosting providers give 'postgres://' or 'postgresql://'; SQLAlchemy needs the driver name.
        for prefix in ('postgres://', 'postgresql://'):
            if url.startswith(prefix):
                return 'postgresql+psycopg://' + url[len(prefix):]
        return url

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
