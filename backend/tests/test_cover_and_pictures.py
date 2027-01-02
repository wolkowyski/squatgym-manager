"""The cover of the gym, which anybody sees, and the photos of the activities and the products (prototype 2026)."""
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db import today
from app.models import Activity, ClassSession, ClassStatus, Picture

PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 40
JPEG = b'\xff\xd8\xff\xe0' + b'0' * 40


def upload(client, path, headers, content=PNG, kind='image/png'):
    return client.put(f'/api{path}/picture', headers=headers, files={'file': ('photo', content, kind)})


def test_the_cover_says_what_the_gym_offers_without_signing_in(client, db):
    gym = client.get('/api/gym')
    assert gym.status_code == 200
    body = gym.json()
    assert [b['name'] for b in body['branches']] == ['Centro', 'Laprida']
    assert {a['name'] for a in body['activities']} == set(db.scalars(select(Activity.name)))
    assert set(body) == {'branches', 'activities', 'weekly_classes'}  # no members, no money of the gym
    zumba = next(a for a in body['activities'] if a['name'] == 'Zumba')
    assert zumba['days'] == sorted(set(zumba['days'])) and zumba['days']
    assert next(a for a in body['activities'] if a['kind'] == 'gym')['days'] == []


def test_the_cover_does_not_count_the_cancelled_classes(client, db):
    before = client.get('/api/gym').json()['weekly_classes']
    week = (ClassSession.day >= today(), ClassSession.day < today() + timedelta(days=7))
    assert before == db.scalar(select(func.count()).where(*week, ClassSession.status != ClassStatus.CANCELLED))
    given = db.scalars(select(ClassSession).where(*week, ClassSession.status != ClassStatus.CANCELLED)).first()
    given.status = ClassStatus.CANCELLED
    db.flush()
    assert client.get('/api/gym').json()['weekly_classes'] == before - 1


@pytest.mark.parametrize(('path', 'username'), [('/activities/2', 'gerencia'), ('/products/1', 'secretaria')])
def test_a_photo_is_seen_by_everybody_and_the_new_one_replaces_it(client, db, login, path, username):
    first = upload(client, path, login(username)).json()['picture_id']
    photo = client.get(f'/api/pictures/{first}')
    assert photo.content == PNG and photo.headers['content-type'] == 'image/png'
    assert 'immutable' in photo.headers['cache-control'] and photo.headers['x-content-type-options'] == 'nosniff'

    second = upload(client, path, login(username), JPEG, 'image/jpeg').json()['picture_id']
    assert second != first and client.get(f'/api/pictures/{first}').status_code == 404
    assert db.scalar(select(func.count(Picture.id))) == 1

    assert client.delete(f'/api{path}/picture', headers=login(username)).json()['picture_id'] is None
    assert client.get(f'/api/pictures/{second}').status_code == 404


def test_the_photo_comes_with_what_it_belongs_to(client, login):
    activity = upload(client, '/activities/2', login('gerencia')).json()['picture_id']
    product = upload(client, '/products/1', login('gerencia')).json()['picture_id']
    activities = client.get('/api/gym').json()['activities']
    stock = client.get('/api/stock', headers=login('gerencia')).json()
    assert next(a for a in activities if a['id'] == 2)['picture_id'] == activity
    assert next(s for s in stock if s['product_id'] == 1)['picture_id'] == product


@pytest.mark.parametrize(('content', 'kind', 'status'), [
    (b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>', 'image/svg+xml', 415),
    (b'<html>', 'image/png', 415),  # it says that it is a PNG and it is not
    (b'', 'image/png', 415),
    (PNG + b'0' * 3_000_000, 'image/png', 413)])
def test_only_photos_of_a_reasonable_size(client, db, login, content, kind, status):
    assert upload(client, '/activities/2', login('gerencia'), content, kind).status_code == status
    assert db.scalar(select(func.count(Picture.id))) == 0


def test_each_photo_is_changed_by_who_changes_the_rest(client, login):
    assert upload(client, '/activities/2', login('secretaria')).status_code == 403
    assert upload(client, '/products/1', login('profesora')).status_code == 403
    assert client.put('/api/activities/2/picture', files={'file': ('a', PNG, 'image/png')}).status_code == 401
    assert upload(client, '/activities/999', login('gerencia')).status_code == 404


def test_editing_an_activity_keeps_its_photo(client, login):
    picture = upload(client, '/activities/2', login('gerencia')).json()['picture_id']
    activity = next(a for a in client.get('/api/activities', headers=login('gerencia')).json() if a['id'] == 2)
    changed = client.put('/api/activities/2', headers=login('gerencia'), json={**activity, 'monthly_fee': '23000'})
    assert changed.json()['picture_id'] == picture
