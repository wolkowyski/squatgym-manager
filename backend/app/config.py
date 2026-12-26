"""Application settings, read from environment variables (or a .env file)."""
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Default for the demo and for development.
DEV_JWT_SECRET = 'solo-para-desarrollo-cambiar-en-produccion'
# Written somewhere in this public repository: anyone could sign a session with them.
PUBLIC_SECRETS = {DEV_JWT_SECRET, 'solo-para-desarrollo-local', 'cambiar-por-un-secreto-largo-y-aleatorio'}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    database_url: str = 'postgresql+psycopg://squatgym:squatgym@127.0.0.1:5433/squatgym'
    jwt_secret: str = DEV_JWT_SECRET
    jwt_minutes: int = 60 * 10  # a working shift
    timezone: str = 'America/Argentina/Buenos_Aires'
    # Day of the month when the fee of that month is due (every month has a 28th).
    fee_due_day: int = Field(default=10, ge=1, le=28)
    # How many days before expiration a fee or a medical certificate counts as "about to expire".
    warning_days: int = 7
    # Days after a missed due date during which a member in arrears (account "Moroso" in the
    # 2026 design) can still come in. After them permiteIngreso() is false.
    # 0 keeps the 2025 requirement (RSW 2.1.2): any overdue fee blocks the entry.
    debt_grace_days: int = 0
    # Surcharge of a month that is paid after its due date ("recargo", interview 1 and RI 3.1.2). The interview does not
    # say how much, so by default there is none.
    late_fee_percent: int = Field(default=0, ge=0, le=100)
    cors_origins: list[str] = ['http://localhost:5173']
    # Folder with the built frontend (served by FastAPI in production).
    frontend_dist: str = '../frontend/dist'
    # Demo deployments: public test users and the default secret. Without it a JWT_SECRET is mandatory.
    demo_mode: bool = False

    @field_validator('database_url')
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        # Hosting providers give 'postgres://' or 'postgresql://'; SQLAlchemy needs the driver name.
        for prefix in ('postgres://', 'postgresql://'):
            if url.startswith(prefix):
                return 'postgresql+psycopg://' + url[len(prefix):]
        return url

    @model_validator(mode='after')
    def require_real_secret_outside_demo(self) -> Settings:
        if not self.demo_mode and (self.jwt_secret in PUBLIC_SECRETS or len(self.jwt_secret) < 32):
            raise ValueError('Set JWT_SECRET to a random text of your own, of 32 characters or more. '
                             'To try the demo, set DEMO_MODE=true instead')
        return self

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
