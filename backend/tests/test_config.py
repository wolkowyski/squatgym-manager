"""Settings: outside the demo the app refuses to sign tokens with the public development secret."""
import pytest
from pydantic import ValidationError

from app.config import DEV_JWT_SECRET, Settings


@pytest.fixture(autouse=True)
def no_secret_in_env(monkeypatch):
    monkeypatch.delenv('JWT_SECRET', raising=False)
    monkeypatch.delenv('DEMO_MODE', raising=False)


def test_demo_mode_accepts_the_development_secret():
    assert Settings(_env_file=None).jwt_secret == DEV_JWT_SECRET


def test_production_without_jwt_secret_does_not_start():
    with pytest.raises(ValidationError, match='JWT_SECRET'):
        Settings(_env_file=None, demo_mode=False)


def test_production_with_its_own_secret_starts():
    settings = Settings(_env_file=None, demo_mode=False, jwt_secret='a-long-random-secret-from-the-environment')
    assert not settings.demo_mode
