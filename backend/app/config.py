"""Application settings, read from environment variables (or a .env file)."""
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Public default, only acceptable for local development and the demo.
DEV_JWT_SECRET = 'solo-para-desarrollo-cambiar-en-produccion'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    database_url: str = 'postgresql+psycopg://squatgym:squatgym@localhost:5433/squatgym'
    jwt_secret: str = DEV_JWT_SECRET
    jwt_minutes: int = 60 * 10  # a working shift
    timezone: str = 'America/Argentina/Buenos_Aires'
    # Day of the month when the fee of that month is due.
    fee_due_day: int = 10
    # How many days before expiration a fee or a medical certificate counts as "about to expire".
    warning_days: int = 7
    # Days after a missed due date during which a member in arrears (account "Moroso" in the
    # 2026 design) can still come in. After them permiteIngreso() is false.
    # 0 keeps the 2025 requirement (RSW 2.1.2): any overdue fee blocks the entry.
    debt_grace_days: int = 0
    cors_origins: list[str] = ['http://localhost:5173']
    # Folder with the built frontend (served by FastAPI in production).
    frontend_dist: str = '../frontend/dist'
    # Demo deployments (public test users). With DEMO_MODE=false a real JWT_SECRET is mandatory.
    demo_mode: bool = True

    @field_validator('database_url')
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        # Hosting providers give 'postgres://' or 'postgresql://'; SQLAlchemy needs the driver name.
        for prefix in ('postgres://', 'postgresql://'):
            if url.startswith(prefix):
                return 'postgresql+psycopg://' + url[len(prefix):]
        return url

    @model_validator(mode='after')
    def require_real_secret_outside_demo(self) -> 'Settings':
        # Tokens signed with a secret published in the repository could be forged by anyone.
        if not self.demo_mode and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError('JWT_SECRET must be set when DEMO_MODE is false')
        return self

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
