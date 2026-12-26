"""Settings: outside the demo the app refuses to sign tokens with a secret that is written in this repository."""
import pytest
from pydantic import ValidationError

from app.config import DEV_JWT_SECRET, PUBLIC_SECRETS, Settings


@pytest.fixture(autouse=True)
def no_settings_in_env(monkeypatch):
    monkeypatch.delenv('JWT_SECRET', raising=False)
    monkeypatch.delenv('DEMO_MODE', raising=False)


def test_the_demo_starts_with_the_development_secret():
    assert Settings(_env_file=None, demo_mode=True).jwt_secret == DEV_JWT_SECRET


@pytest.mark.parametrize('secret', [None, *PUBLIC_SECRETS, 'corto'])
def test_without_a_secret_of_its_own_it_does_not_start(secret):
    with pytest.raises(ValidationError, match='JWT_SECRET'):
        Settings(_env_file=None, **({'jwt_secret': secret} if secret else {}))


def test_with_its_own_secret_it_starts():
    settings = Settings(_env_file=None, jwt_secret='a-long-random-secret-from-the-environment')
    assert not settings.demo_mode
