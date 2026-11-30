"""Application settings, read from environment variables (or a .env file)."""
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    database_url: str = 'postgresql+psycopg://squatgym:squatgym@localhost:5433/squatgym'
    jwt_secret: str = 'solo-para-desarrollo-cambiar-en-produccion'
    jwt_minutes: int = 60 * 10  # a working shift
    timezone: str = 'America/Argentina/Buenos_Aires'
    # Day of the month when the monthly fee expires (paid month M covers until day N of M+1).
    fee_due_day: int = 10
    # How many days before expiration a fee or a medical certificate counts as "about to expire".
    warning_days: int = 7
    cors_origins: list[str] = ['http://localhost:5173']
    # Folder with the built frontend (served by FastAPI in production).
    frontend_dist: str = '../frontend/dist'
    demo_mode: bool = True

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
