"""Sign-in: the brake for whoever guesses passwords, and the temporary passwords (RNF 1.11, RSW 10.1.5)."""
from datetime import timedelta

import pytest

from app import db as app_db
from app.models import AuditLog
from app.routers import auth
from app.seed import DEMO_PASSWORD
from app.services.throttle import ADDRESS_TRIES, USER_TRIES


def sign_in(client, username, password):
    return client.post('/api/auth/token', data={'username': username, 'password': password})


def test_five_wrong_passwords_make_the_next_one_wait(client, db, monkeypatch):
    for _ in range(USER_TRIES):
        assert sign_in(client, 'secretaria', 'no es').status_code == 401
    # Not even the right one: otherwise the answer would tell whoever is guessing.
    blocked = sign_in(client, ' SECRETARIA ', DEMO_PASSWORD)
    assert blocked.status_code == 429 and 'minutos' in blocked.json()['detail']
    assert int(blocked.headers['Retry-After']) > 0
    assert db.query(AuditLog).filter_by(action='login_blocked').count() == 1
    assert sign_in(client, 'gerencia', DEMO_PASSWORD).status_code == 200
    later = app_db.now() + timedelta(minutes=16)
    monkeypatch.setattr(auth, 'now', lambda: later)
    assert sign_in(client, 'secretaria', DEMO_PASSWORD).status_code == 200


def test_a_right_password_forgets_the_wrong_ones(client):
    for _ in range(3):
        for _ in range(USER_TRIES - 1):
            assert sign_in(client, 'asesor', 'no es').status_code == 401
        assert sign_in(client, 'asesor', DEMO_PASSWORD).status_code == 200


def test_one_password_on_many_users_also_waits(client):
    codes = [sign_in(client, f'usuario{i}', 'squat123').status_code for i in range(ADDRESS_TRIES + 1)]
    assert codes == [401] * ADDRESS_TRIES + [429]


@pytest.mark.parametrize('path', ['/api/members', '/api/notifications', '/api/branches', '/api/tasks'])
def test_with_a_temporary_password_there_is_only_one_thing_to_do(client, login, path):
    users = client.get('/api/users', headers=login('gerencia')).json()
    secretary = next(u['id'] for u in users if u['username'] == 'secretaria')
    reset = client.post(f'/api/users/{secretary}/reset-password', headers=login('gerencia'))
    temporary = reset.json()['temporary_password']
    headers = {'Authorization': f'Bearer {sign_in(client, "secretaria", temporary).json()["access_token"]}'}
    assert client.get('/api/auth/me', headers=headers).json()['must_change_password']
    assert client.get(path, headers=headers).status_code == 403
    change = {'current_password': temporary, 'new_password': 'una-mia-2026'}
    new = client.post('/api/auth/password', headers=headers, json=change)
    assert client.get(path, headers={'Authorization': f'Bearer {new.json()["access_token"]}'}).status_code == 200
