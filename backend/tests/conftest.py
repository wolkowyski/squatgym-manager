"""Test setup: a separate PostgreSQL database with the schema from the Alembic migrations
and the demo data. Each test runs inside a transaction that is rolled back at the end,
so tests do not affect each other (the app's commits become savepoints)."""
import os

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command

BASE_URL = os.environ.get('TEST_DATABASE_URL',
                          'postgresql+psycopg://squatgym:squatgym@127.0.0.1:5433/squatgym_test')
os.environ.update(DATABASE_URL=BASE_URL, DEMO_MODE='true')  # before importing the app

from app.db import engine as app_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD, Seeder  # noqa: E402
from app.services.throttle import logins  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _create_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database='postgres'), isolation_level='AUTOCOMMIT')
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{target.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope='session')
def engine():
    _create_database(BASE_URL)
    config = Config(os.path.join(BACKEND, 'alembic.ini'))
    config.set_main_option('script_location', os.path.join(BACKEND, 'alembic'))
    command.upgrade(config, 'head')
    with Session(app_engine) as db:
        Seeder(db).run()
    yield app_engine
    app_engine.dispose()


@pytest.fixture
def db(engine):
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode='create_savepoint', expire_on_commit=False)
    yield session
    session.close()
    outer.rollback()
    connection.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    logins.clear()
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def login(client):
    cache = {}

    def headers(username: str) -> dict:
        if username not in cache:
            r = client.post('/api/auth/token', data={'username': username, 'password': DEMO_PASSWORD})
            assert r.status_code == 200, r.text
            cache[username] = {'Authorization': f'Bearer {r.json()["access_token"]}'}
        return cache[username]

    return headers
