"""What the interviews and the prototype of 2026 asked for: surcharge, own tasks, stock counts, history of sales,
catalogue of activities, members who stopped coming and the profile of each employee."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.config import get_settings
from app.db import today
from app.models import CheckIn, ClassSession, ClassStatus, Member, Notification, Payment
from app.services.fees import add_months, amount_for, month_start


@pytest.fixture
def surcharge(monkeypatch):
    monkeypatch.setattr(get_settings(), 'late_fee_percent', 10)


def _first(client, headers, estado, **params):
    found = client.get('/api/members', params={'estado': estado, 'limit': 200, **params}, headers=headers)
    items = found.json()['items']
    assert items, f'the demo has no members in "{estado}"'
    return items[0]


# ---- surcharge --------------------------------------------------------------------
def test_a_late_month_is_charged_with_its_surcharge(client, db, login, surcharge):
    desk = login('secretaria')
    member = db.get(Member, _first(client, desk, 'morosos')['id'])
    fees = client.get(f'/api/members/{member.id}/account', headers=desk).json()['fees']
    late = (member.activity.monthly_fee * Decimal('1.1')).quantize(Decimal('0.01'))
    assert Decimal(fees['overdue_fee']) == late
    assert Decimal(fees['debt']) == late * len(fees['overdue'])

    body = {'member_id': member.id, 'method': 'cash', 'branch_id': member.branch_id}
    overdue = client.post('/api/payments', json={**body, 'period': fees['overdue'][0]}, headers=desk)
    period = add_months(month_start(today()), 2)
    ahead = client.post('/api/payments', json={**body, 'period': str(period)}, headers=desk)
    assert Decimal(overdue.json()['amount']) == late
    assert Decimal(ahead.json()['amount']) == member.activity.monthly_fee


def test_the_portal_charges_what_it_shows(client, db, login, surcharge):
    member_login = login('socio')
    account = client.get('/api/portal/account', headers=member_login).json()
    due = Decimal(account['amount_due'])
    assert due == Decimal(account['fees']['overdue_fee']) * len(account['fees']['overdue']) > 0
    card = {'number': '4242424242424242', 'holder': 'SANTIAGO DUARTE', 'expiry': '12/40', 'cvv': '123'}
    paid = client.post('/api/portal/payments', json={'method': 'debit', 'card': card}, headers=member_login)
    assert Decimal(paid.json()['amount']) == due
    ids = [p['id'] for p in paid.json()['payments']]
    assert sum(db.get(Payment, i).amount for i in ids) == due


def test_without_a_configured_surcharge_there_is_none(db):
    member = db.query(Member).first()
    assert amount_for(member, overdue=True) == member.activity.monthly_fee


# ---- tasks ------------------------------------------------------------------------
def test_everybody_writes_down_their_own_tasks(client, login):
    desk = login('secretaria')
    me = client.get('/api/auth/me', headers=desk).json()
    body = {'title': 'Llamar al proveedor', 'assigned_to_id': me['id'], 'branch_id': 1}
    task = client.post('/api/tasks', json=body, headers=desk).json()
    renamed = client.patch(f'/api/tasks/{task["id"]}', json={'title': 'Llamar a Arcor'}, headers=desk)
    assert renamed.json()['title'] == 'Llamar a Arcor'
    assert client.delete(f'/api/tasks/{task["id"]}', headers=desk).status_code == 204
    assert task['id'] not in [t['id'] for t in client.get('/api/tasks', headers=desk).json()]


def test_a_task_belongs_to_whoever_wrote_it(client, login):
    desk, boss = login('secretaria'), login('gerencia')
    me, other = (client.get('/api/auth/me', headers=h).json()['id'] for h in (desk, login('profesora')))
    body = {'title': 'Revisar vestuarios', 'branch_id': 1}
    assert client.post('/api/tasks', json={**body, 'assigned_to_id': other}, headers=desk).status_code == 403
    assert client.post('/api/tasks', json={**body, 'assigned_to_id': me}, headers=login('socio')).status_code == 403
    task = client.post('/api/tasks', json={**body, 'assigned_to_id': me}, headers=boss).json()['id']
    assert client.delete(f'/api/tasks/{task}', headers=desk).status_code == 403
    client.post(f'/api/tasks/{task}/done', headers=desk)
    assert client.delete(f'/api/tasks/{task}', headers=boss).status_code == 409


# ---- stock ------------------------------------------------------------------------
def test_a_count_fixes_the_stock_and_tells_the_managers(client, db, login):
    desk = login('secretaria')
    row = client.get('/api/stock', params={'branch_id': 1}, headers=desk).json()[0]
    count = {'branch_id': 1, 'product_id': row['product_id'], 'counted': row['quantity'] - 2, 'reason': 'Rotura'}
    assert client.post('/api/stock/counts', json=count, headers=desk).json()['difference'] == -2
    after = client.get('/api/stock', params={'branch_id': 1}, headers=desk).json()[0]
    assert after['quantity'] == row['quantity'] - 2
    move = client.get('/api/stock/movements', params={'kind': 'adjustment'}, headers=desk).json()[0]
    assert (move['quantity'], move['reference']) == (-2, 'Rotura')
    notes = db.query(Notification).filter_by(kind='stock_difference').all()
    assert [n.title for n in notes] == [f'Faltan 2 de {row["product"]} en Centro']
    # The same count again agrees with the system: nothing moves and nobody is told.
    assert client.post('/api/stock/counts', json=count, headers=desk).json()['difference'] == 0
    assert db.query(Notification).filter_by(kind='stock_difference').count() == 1
    assert client.post('/api/stock/counts', json={**count, 'counted': -1}, headers=desk).status_code == 422
    assert client.post('/api/stock/counts', json=count, headers=login('profesora')).status_code == 403


def test_sales_of_the_day_by_shift_and_method(client, login):
    desk = login('secretaria')
    stock = client.get('/api/stock', params={'branch_id': 1}, headers=desk).json()
    before = client.get('/api/stock/sales', params={'branch_id': 1}, headers=desk).json()
    items = [{'product_id': r['product_id'], 'quantity': 1} for r in stock[:2]]
    sale = client.post('/api/stock/sales', json={'branch_id': 1, 'items': items, 'method': 'qr'}, headers=desk).json()
    after = client.get('/api/stock/sales', params={'branch_id': 1}, headers=desk).json()
    row = next(r for r in after['items'] if r['reference'] == sale['reference'])
    assert (row['units'], row['method'], Decimal(row['total'])) == (2, 'qr', Decimal(sale['total']))
    assert after['count'] == before['count'] + 1
    assert Decimal(after['total']) - Decimal(before['total']) == Decimal(sale['total'])
    assert sum(Decimal(v) for v in after['by_method'].values()) == Decimal(after['total'])
    shifts = [client.get('/api/stock/sales', params={'branch_id': 1, 'shift': s}, headers=desk).json()['count']
              for s in ('morning', 'afternoon')]
    assert sum(shifts) == after['count']
    other = client.get('/api/stock/sales', params={'branch_id': 2}, headers=desk).json()['items']
    assert sale['reference'] not in [r['reference'] for r in other]


# ---- activities, members and profile ------------------------------------------------
def test_managers_keep_the_catalogue_of_activities(client, login):
    boss, desk = login('encargado'), login('secretaria')
    body = {'name': 'Funcional', 'kind': 'group', 'description': 'Circuitos', 'monthly_fee': '21000'}
    assert client.post('/api/activities', json=body, headers=desk).status_code == 403
    activity = client.post('/api/activities', json=body, headers=boss).json()
    assert client.post('/api/activities', json={**body, 'name': 'FUNCIONAL'}, headers=boss).status_code == 409
    url = f'/api/activities/{activity["id"]}'
    dearer = client.put(url, json={**body, 'monthly_fee': '23500'}, headers=boss).json()
    assert Decimal(dearer['monthly_fee']) == 23500
    assert client.put(url, json={**body, 'monthly_fee': '-1'}, headers=boss).status_code == 422


def test_absent_members_are_the_ones_who_stopped_coming(client, db, login):
    desk = login('secretaria')
    limit = today() - timedelta(days=30)
    absent = client.get('/api/members', params={'estado': 'ausentes', 'limit': 200}, headers=desk).json()['items']
    assert absent
    for row in absent:
        last = [c.at.date() for c in db.query(CheckIn).filter_by(member_id=row['id'], allowed=True)]
        assert row['last_visit'] == (str(max(last)) if last else None)
        assert max(last, default=date.min) < limit


def test_an_employee_updates_their_own_contact(client, login):
    teacher = login('profesora')
    me = client.put('/api/auth/profile', json={'phone': '362 4111222', 'email': 'profe@example.com'}, headers=teacher)
    assert (me.json()['phone'], me.json()['email']) == ('362 4111222', 'profe@example.com')
    assert client.put('/api/auth/profile', json={'email': 'no es un correo'}, headers=teacher).status_code == 422
    assert client.put('/api/auth/profile', json={'phone': '1'}, headers=login('socio')).status_code == 409


# ---- notices ----------------------------------------------------------------------
def test_a_message_inside_the_system_reaches_its_readers(client, login):
    desk = login('secretaria')
    body = {'channel': 'system', 'subject': 'Cambia el salón', 'body': 'Zumba va al Salón 2.'}
    sent = client.post('/api/messages', json={**body, 'audience': 'staff:teacher'}, headers=desk).json()
    assert sent['status'] == 'delivered' and 'Valeria Romero' in [r['name'] for r in sent['recipients']]
    received = client.get('/api/notifications', headers=login('profesora')).json()
    note = next(n for n in received if n['kind'] == 'message')
    assert (note['title'], note['body'], note['read']) == ('Cambia el salón', 'Zumba va al Salón 2.', False)
    assert not [n for n in client.get('/api/notifications', headers=login('asesor')).json() if n['kind'] == 'message']
    # A member without a user would never read it: the system says so instead of calling it delivered.
    members = client.get('/api/members', params={'limit': 200}, headers=desk).json()['items']
    alone = next(m for m in members
                 if not client.get(f'/api/members/{m["id"]}', headers=desk).json()['portal_username'])
    unread = client.post('/api/messages', json={**body, 'audience': 'member', 'member_id': alone['id']}, headers=desk)
    assert unread.status_code == 422 and 'usuario' in unread.json()['detail']


# ---- classes ----------------------------------------------------------------------
def test_who_can_take_a_class_when_its_teacher_is_missing(client, db, login):
    boss = login('encargado')
    session = db.query(ClassSession).filter(ClassSession.day > today(), ClassSession.teacher_id.is_not(None),
                                            ClassSession.status == ClassStatus.SCHEDULED).first()
    others = client.get('/api/teachers', headers=boss).json()
    assert not any(t['busy'] for t in others)
    free = next(t['id'] for t in others if t['id'] != session.teacher_id)
    db.add(ClassSession(activity_id=session.activity_id, branch_id=session.branch_id, teacher_id=free, room='Patio',
                        day=session.day, start_time=session.start_time, end_time=session.end_time, capacity=10))
    db.commit()
    at_that_time = {t['id']: t['busy'] for t in
                    client.get('/api/teachers', params={'class_id': session.id}, headers=boss).json()}
    assert at_that_time[free] and not at_that_time[session.teacher_id]


def test_the_fullest_classes_and_the_ones_with_less_demand(client, login):
    slots = client.get('/api/reports/dashboard', headers=login('gerencia')).json()['class_demand']
    shares = [s['enrolled'] / s['capacity'] for s in slots]
    assert len(slots) > 2 and shares == sorted(shares, reverse=True)
    assert {s['branch'] for s in slots} == {'Centro', 'Laprida'}
