"""Cases at the edges of the requirements: hours near midnight, roles that try to go further than they should,
data the database does not accept and stock that runs out."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select, text

from app import db as app_db
from app.models import (CheckIn, ClassSession, ClassStatus, Employee, Member, MemberStatus, Notification, Payment,
                        Product, Role, Stock, StockMovement, User, WorkDay)

TZ = ZoneInfo('America/Argentina/Buenos_Aires')


def user_id(db, username: str) -> int:
    return db.scalar(select(User.id).where(User.username == username))


# ---- the day of the gym is the one of Argentina, not the one of the server ------------------
def test_an_entry_at_22_30_belongs_to_that_day(client, login, db):
    h, day = login('asesor'), date(2026, 3, 31)
    member = db.scalar(select(Member))
    db.add(CheckIn(member_id=member.id, branch_id=1, at=datetime.combine(day, time(22, 30), TZ), allowed=True,
                   reasons=[], registered_by_id=user_id(db, 'asesor')))
    db.commit()
    same_day = {'since': day.isoformat(), 'until': day.isoformat()}
    assert client.get('/api/checkins', headers=h, params=same_day).json()['total'] == 1
    row = client.get('/api/reports/attendance', headers=login('gerencia'), params=same_day).json()['rows'][0]
    assert row[0] == '31/03/2026 22:30'


def test_a_payment_on_the_last_night_of_the_month_counts_in_that_month(client, login, db):
    member = db.scalar(select(Member))
    db.add(Payment(member_id=member.id, period=date(2030, 1, 1), amount=123, method='cash', branch_id=1,
                   paid_at=datetime(2030, 1, 31, 22, 0, tzinfo=TZ), registered_by_id=user_id(db, 'secretaria')))
    db.commit()
    data = client.get('/api/reports/dashboard', headers=login('gerencia'),
                      params={'since': '2030-01-01', 'until': '2030-01-31'}).json()
    assert [m['period'] for m in data['income_by_month']] == ['Enero 2030']
    assert sum(float(b['fee_income']) for b in data['branches']) == 123


# ---- roles and sessions ----------------------------------------------------------------------
def test_a_branch_manager_cannot_touch_a_management_account(client, login, db):
    h, boss = login('encargado'), user_id(db, 'gerencia')
    for change in ({'role': 'secretary'}, {'is_active': False}, {'full_name': 'Otra persona'}):
        assert client.patch(f'/api/users/{boss}', headers=h, json=change).status_code == 403
    assert db.get(User, boss).role == Role.MANAGER


def test_a_new_password_closes_the_sessions_that_were_open(client, login, db):
    intruder, manager = login('secretaria'), login('gerencia')
    url = f'/api/users/{user_id(db, "secretaria")}/reset-password'
    assert client.post(url, headers=manager).status_code == 200
    assert client.get('/api/auth/me', headers=intruder).status_code == 401


def test_changing_your_own_password_keeps_you_in(client, login):
    h = login('asesor')
    r = client.post('/api/auth/password', headers=h, json={'current_password': 'squatgym',
                                                           'new_password': 'otra-clave-larga'})
    assert client.get('/api/auth/me', headers=h).status_code == 401
    new = {'Authorization': f'Bearer {r.json()["access_token"]}'}
    assert client.get('/api/auth/me', headers=new).status_code == 200


def test_members_are_not_staff(client, login, db):
    h, member = login('encargado'), user_id(db, 'socio')
    assert member not in {u['id'] for u in client.get('/api/staff-users', headers=h).json()}
    task = {'title': 'Limpiar la sala', 'assigned_to_id': member, 'branch_id': 1}
    assert client.post('/api/tasks', headers=h, json=task).status_code == 422
    employee = {'first_name': 'Ana', 'last_name': 'Paz', 'dni': '30111222', 'job': 'member', 'branch_id': 1}
    assert client.post('/api/employees', headers=h, json=employee).status_code == 422


# ---- data the database rejects is an error of the request, not of the server -----------------
@pytest.mark.parametrize('method,url,body,expected', [
    ('post', '/api/members', {'address': 'x' * 121}, 422),
    ('post', '/api/members', {'activity_id': 999}, 404),
    ('patch', '/api/members/1', {'activity_id': 999}, 422),
    ('patch', '/api/members/1', {'last_name': None}, 422),
    ('patch', '/api/members/1', {'notes': 'con un nulo \x00'}, 422),
    ('patch', '/api/users/99999999999', {'full_name': 'Nadie'}, 422),
    ('get', '/api/reports/sales?branch_id=99', None, 404),
    ('get', '/api/restock/orders?status=perdido', None, 422),
    ('get', '/api/no-existe', None, 404),
])
def test_bad_data_never_ends_in_a_500(client, login, method, url, body, expected):
    if method == 'post':
        body = {'first_name': 'Ana', 'last_name': 'Paz', 'dni': '30111222', 'activity_id': 1, 'branch_id': 1, **body}
    r = client.request(method, url, headers=login('gerencia'), json=body)
    assert r.status_code == expected, r.text
    assert r.json()['detail']


def test_names_with_accents_and_quotes(client, login):
    h = login('secretaria')
    body = {'first_name': 'Íñigo', 'last_name': "O'Álvarez", 'dni': '30111222', 'activity_id': 1, 'branch_id': 1}
    member = client.post('/api/members', headers=h, json=body).json()['member']
    for q in ("o'alvarez", 'ÍÑIGO', "inigo o'al"):
        found = client.get('/api/members', headers=h, params={'q': q}).json()['items']
        assert [m['id'] for m in found] == [member['id']], q
    name = 'certificado "médico" de Íñigo – 2026.pdf'
    url = f'/api/members/{member["id"]}/documents'
    doc = client.post(url, headers=h, files={'file': (name, b'%PDF-1.4', 'application/pdf')}).json()
    r = client.get(f'{url}/{doc["id"]}', headers=h)
    assert r.status_code == 200 and r.content == b'%PDF-1.4'


def test_when_the_database_is_down_the_api_says_so(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app import main
    nowhere = create_engine('postgresql+psycopg://nobody:x@127.0.0.1:1/none', connect_args={'connect_timeout': 2})
    monkeypatch.setattr(main, 'SessionLocal', sessionmaker(bind=nowhere))
    r = TestClient(main.app, raise_server_exceptions=False).get('/api/health')
    assert r.status_code == 503 and 'base de datos' in r.json()['detail']


# ---- stock, classes and work days ------------------------------------------------------------
def test_new_units_do_not_keep_the_expiry_date_of_the_ones_that_ran_out(client, login, db):
    h, product = login('secretaria'), db.scalar(select(Product).where(Product.perishable))
    here, there = (db.scalar(select(Stock).where(Stock.product_id == product.id, Stock.branch_id == b))
                   for b in (1, 2))
    old, fresh = app_db.today() - timedelta(days=3), app_db.today() + timedelta(days=200)
    here.quantity, here.expires_on, there.quantity, there.expires_on = 0, old, 0, old
    db.commit()
    client.post('/api/stock/purchases', headers=h, json={'branch_id': 1, 'product_id': product.id, 'quantity': 5})
    assert here.expires_on is None
    client.post('/api/stock/purchases', headers=h, json={'branch_id': 1, 'product_id': product.id, 'quantity': 5,
                                                         'expires_on': fresh.isoformat()})
    assert here.expires_on == fresh
    client.post('/api/stock/transfers', headers=h, json={'product_id': product.id, 'from_branch_id': 1,
                                                         'to_branch_id': 2, 'quantity': 4})
    assert (there.quantity, there.expires_on) == (4, fresh)


def test_nobody_joins_a_class_after_leaving_the_gym_or_after_it_ended(client, login, db):
    h = login('secretaria')
    session = db.scalar(select(ClassSession).where(ClassSession.day > app_db.today(),
                                                   ClassSession.status == ClassStatus.SCHEDULED))
    enrolled = {e.member_id for e in session.enrollments}
    left = db.scalar(select(Member).where(Member.status == MemberStatus.INACTIVE))
    active = db.scalar(select(Member).where(Member.status == MemberStatus.ACTIVE, Member.id.not_in(enrolled)))
    url = f'/api/classes/{session.id}/enrollments'
    r = client.post(url, headers=h, params={'member_id': left.id})
    assert r.status_code == 409 and 'baja' in r.json()['detail']
    session.day, session.start_time, session.end_time = app_db.today(), time(0, 0), time(0, 0)
    db.commit()
    assert client.post(url, headers=h, params={'member_id': active.id}).status_code == 409


def test_the_exit_of_another_day_is_corrected_not_marked(client, login, db):
    employee = db.scalar(select(Employee))
    forgotten = WorkDay(employee_id=employee.id, branch_id=1, day=app_db.today() - timedelta(days=1),
                        check_in=time(0, 0), registered_by_id=user_id(db, 'encargado'))
    db.add(forgotten)
    db.commit()
    r = client.patch(f'/api/workdays/{forgotten.id}/check-out', headers=login('encargado'))
    assert r.status_code == 409 and forgotten.check_out is None


# ---- notifications ---------------------------------------------------------------------------
def test_the_front_desk_sees_its_notices_among_hundreds_of_personal_ones(client, login, db):
    h, member = login('secretaria'), user_id(db, 'socio')
    client.get('/api/notifications', headers=h)
    later = app_db.now() + timedelta(minutes=5)
    db.add_all(Notification(kind='fee_due', title=f'Aviso {n}', user_id=member, created_at=later) for n in range(600))
    db.commit()
    kinds = {n['kind'] for n in client.get('/api/notifications', headers=h).json()}
    assert 'fee_overdue' in kinds and 'low_stock' in kinds


def test_the_connection_uses_the_time_zone_of_the_gym(db):
    assert db.scalar(text('show timezone')) == 'America/Argentina/Buenos_Aires'


def test_the_demo_has_nothing_in_the_future(db):
    for moment in (CheckIn.at, Payment.paid_at, StockMovement.at):
        assert db.scalar(select(func.max(moment))) <= app_db.now()
