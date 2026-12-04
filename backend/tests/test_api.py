"""API tests, grouped by ERS requirement. Each test name says which RSW it checks
(see docs/trazabilidad.md)."""
from datetime import date, timedelta

from sqlalchemy import func, select

from app.db import today
from app.models import (AuditLog, ClassSession, ClassStatus, Machine, Member, MemberStatus, Message, Notification,
                        Payment, Stock)
from app.services.fees import fee_status, paid_periods


def new_member(client, h, **extra):
    body = {'first_name': 'Juana', 'last_name': 'Prueba', 'dni': '45999111', 'activity_id': 1, 'branch_id': 1,
            'phone': '362 4111111', 'email': 'juana@example.com', 'birth_date': '1999-05-05',
            'medical_certificate_until': (today() + timedelta(days=200)).isoformat(), **extra}
    r = client.post('/api/members', json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def debtor(db) -> Member:
    for m in db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE)):
        if fee_status(m, paid_periods(db, [m.id])[m.id], today()).overdue:
            return m
    raise AssertionError('the demo data should have debtors')


# ---- RNF 1.11 / RU10: authentication and roles --------------------------------
def test_login_and_me(client, login):
    me = client.get('/api/auth/me', headers=login('gerencia')).json()
    assert me['role'] == 'manager' and 'reports.read' in me['permissions']


def test_login_wrong_password_and_missing_token(client):
    assert client.post('/api/auth/token', data={'username': 'gerencia', 'password': 'x'}).status_code == 401
    assert client.get('/api/members').status_code == 401


def test_rnf_1_6_roles_restrict_functions(client, login):
    assert client.post('/api/members', json={}, headers=login('profesora')).status_code == 403
    assert client.get('/api/payments', headers=login('mantenimiento')).status_code == 403
    assert client.get('/api/reports/dashboard', headers=login('secretaria')).status_code == 403
    assert client.get('/api/machines', headers=login('mantenimiento')).status_code == 200


def test_rsw_10_1_1_users_and_10_1_5_password_reset(client, login, db):
    h = login('gerencia')
    r = client.post('/api/users', headers=h, json={'username': 'nuevo.asesor', 'full_name': 'Nuevo Asesor',
                                                   'role': 'advisor', 'branch_id': 1, 'password': 'temporal123'})
    assert r.status_code == 201 and r.json()['must_change_password']
    temp = client.post(f'/api/users/{r.json()["id"]}/reset-password', headers=h).json()['temporary_password']
    token = client.post('/api/auth/token', data={'username': 'nuevo.asesor', 'password': temp})
    assert token.status_code == 200
    # A branch manager cannot create management accounts.
    r = client.post('/api/users', headers=login('encargado'), json={
        'username': 'otro.gerente', 'full_name': 'X Y', 'role': 'manager', 'password': 'temporal123'})
    assert r.status_code == 403


def test_change_password_and_preferences(client, login):
    h = login('asesor')
    assert client.post('/api/auth/password', headers=h, json={'current_password': 'mala', 'new_password':
                                                              'otra-clave-1'}).status_code == 400
    assert client.post('/api/auth/password', headers=h, json={'current_password': 'squatgym', 'new_password':
                                                              'otra-clave-1'}).status_code == 204
    me = client.put('/api/auth/preferences', headers=h, json={'email': True, 'in_app': True}).json()
    assert me['preferences']['email'] is True


# ---- RU1: members ---------------------------------------------------------------
def test_rsw_1_1_1_and_1_1_2_register_member_without_duplicated_dni(client, login):
    h = login('secretaria')
    data = new_member(client, h)
    assert data['access']['allowed'] is True or data['fees']['pending']
    again = client.post('/api/members', headers=h, json={'first_name': 'Otra', 'last_name': 'Persona',
                                                         'dni': '45999111', 'activity_id': 1, 'branch_id': 1})
    assert again.status_code == 409
    bad = client.post('/api/members', headers=h, json={'first_name': '', 'last_name': 'X', 'dni': '12',
                                                       'activity_id': 1, 'branch_id': 1})
    assert bad.status_code == 422


def test_rsw_1_1_3_changes_are_audited(client, login, db):
    h = login('secretaria')
    member_id = new_member(client, h)['member']['id']
    r = client.patch(f'/api/members/{member_id}', headers=h, json={'phone': '362 4999999'})
    assert r.status_code == 200
    history = client.get(f'/api/members/{member_id}/history', headers=h).json()
    update = next(e for e in history if e['action'] == 'update')
    assert update['detail']['phone'] == ['362 4111111', '362 4999999']


def test_rsw_1_1_4_search_from_any_branch_is_logged(client, login, db):
    h = login('secretaria.laprida')
    member = db.scalar(select(Member).where(Member.branch_id == 1))
    found = client.get('/api/members', headers=h, params={'q': member.dni}).json()
    assert found['items'][0]['id'] == member.id
    assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == 'search')) >= 1


def test_member_filters(client, login):
    h = login('secretaria')
    debtors = client.get('/api/members', headers=h, params={'estado': 'morosos', 'limit': 200}).json()['items']
    assert debtors and all(not m['fee_up_to_date'] for m in debtors)
    blocked = client.get('/api/members', headers=h, params={'estado': 'bloqueados', 'limit': 200}).json()['items']
    assert all(not m['access']['allowed'] for m in blocked)


def test_baja_and_re_enrolment_history(client, login):
    h = login('encargado')
    member_id = new_member(client, h)['member']['id']
    r = client.post(f'/api/members/{member_id}/status', headers=h, json={'status': 'inactive', 'reason': 'Mudanza'})
    assert r.json()['member']['status'] == 'inactive'
    r = client.post(f'/api/members/{member_id}/status', headers=h, json={'status': 'active'})
    assert [c['status'] for c in r.json()['status_history']] == ['active', 'inactive', 'active']


def test_rsw_1_1_6_documents(client, login):
    h = login('secretaria')
    member_id = new_member(client, h)['member']['id']
    ok = client.post(f'/api/members/{member_id}/documents', headers=h, data={'kind': 'certificate'},
                     files={'file': ('certificado.pdf', b'%PDF-1.4 demo', 'application/pdf')})
    assert ok.status_code == 201
    doc_id = ok.json()['id']
    assert client.get(f'/api/members/{member_id}/documents/{doc_id}', headers=h).content == b'%PDF-1.4 demo'
    bad = client.post(f'/api/members/{member_id}/documents', headers=h,
                      files={'file': ('virus.exe', b'MZ', 'application/octet-stream')})
    assert bad.status_code == 415


# ---- RU2 / RU15: entry control ------------------------------------------------------
def test_rsw_2_1_2_up_to_date_member_can_enter(client, login):
    h = login('asesor')
    member = new_member(client, login('secretaria'))['member']
    client.post('/api/payments', headers=login('secretaria'),
                json={'member_id': member['id'], 'period': today().isoformat(), 'method': 'cash', 'branch_id': 1})
    r = client.post('/api/checkins', headers=h, json={'dni': member['dni'], 'branch_id': 1})
    assert r.status_code == 201 and r.json()['allowed'] is True


def test_rsw_2_1_3_debtor_is_blocked_and_the_attempt_is_recorded(client, login, db):
    m = debtor(db)
    r = client.post('/api/checkins', headers=login('asesor'), json={'dni': m.dni, 'branch_id': m.branch_id})
    body = r.json()
    assert r.status_code == 201 and body['allowed'] is False
    assert any('Cuota vencida' in reason for reason in body['reasons'])
    history = client.get('/api/checkins', headers=login('asesor'),
                         params={'member_id': m.id, 'allowed': False}).json()
    assert history['items'][0]['id'] == body['id']


def test_expired_certificate_blocks(client, login):
    member = new_member(client, login('secretaria'), dni='45999222',
                        medical_certificate_until=(today() - timedelta(days=1)).isoformat())['member']
    r = client.post('/api/checkins', headers=login('asesor'), json={'member_id': member['id'], 'branch_id': 1})
    assert any('Certificado médico vencido' in reason for reason in r.json()['reasons'])


def test_unknown_dni(client, login):
    r = client.post('/api/checkins', headers=login('asesor'), json={'dni': '11111111', 'branch_id': 1})
    assert r.status_code == 404


# ---- RU3: payments --------------------------------------------------------------------
def test_rsw_3_1_1_payment_and_3_1_2_statement(client, login, db):
    m = debtor(db)
    h = login('secretaria')
    before = client.get(f'/api/members/{m.id}/account', headers=h).json()
    period = before['fees']['overdue'][0]
    r = client.post('/api/payments', headers=h, json={'member_id': m.id, 'period': period, 'method': 'transfer',
                                                     'branch_id': m.branch_id})
    assert r.status_code == 201 and float(r.json()['amount']) == float(m.activity.monthly_fee)
    after = client.get(f'/api/members/{m.id}/account', headers=h).json()
    assert period not in after['fees']['overdue']
    assert client.post('/api/payments', headers=h, json={'member_id': m.id, 'period': period, 'method': 'cash',
                                                         'branch_id': 1}).status_code == 409


def test_rsw_3_1_4_void_keeps_history_and_frees_the_period(client, login, db):
    payment = db.scalar(select(Payment).where(Payment.voided.is_(False)).order_by(Payment.id.desc()))
    assert client.post(f'/api/payments/{payment.id}/void', headers=login('secretaria'),
                       json={'reason': 'Error de carga'}).status_code == 403
    r = client.post(f'/api/payments/{payment.id}/void', headers=login('encargado'), json={'reason': 'Error de carga'})
    assert r.json()['voided'] is True
    again = client.post('/api/payments', headers=login('secretaria'), json={
        'member_id': payment.member_id, 'period': payment.period.isoformat(), 'method': 'cash', 'branch_id': 1})
    assert again.status_code == 201


def test_rsw_3_1_5_receipt_pdf(client, login, db):
    payment = db.scalar(select(Payment).limit(1))
    r = client.get(f'/api/payments/{payment.id}/receipt', headers=login('secretaria'))
    assert r.status_code == 200 and r.content.startswith(b'%PDF')


# ---- RU4 / RU14: classes ------------------------------------------------------------------
def future_day(weekday=0) -> date:
    day = today() + timedelta(days=60)
    return day + timedelta(days=(weekday - day.weekday()) % 7)


def test_rsw_4_1_1_create_weekly_classes_and_room_overlap(client, login):
    h = login('encargado')
    body = {'activity_id': 2, 'branch_id': 1, 'teacher_id': None, 'room': 'Salón 3', 'day': future_day().isoformat(),
            'start_time': '09:00', 'end_time': '10:00', 'capacity': 2, 'repeat_weeks': 3}
    r = client.post('/api/classes', headers=h, json=body)
    assert r.status_code == 201 and len(r.json()) == 3
    clash = client.post('/api/classes', headers=h, json={**body, 'start_time': '09:30', 'end_time': '10:30',
                                                         'repeat_weeks': 1})
    assert clash.status_code == 409


def test_quota_is_respected(client, login, db):
    h = login('encargado')
    session = client.post('/api/classes', headers=h, json={
        'activity_id': 3, 'branch_id': 2, 'room': 'Salón B', 'day': future_day(2).isoformat(),
        'start_time': '07:00', 'end_time': '08:00', 'capacity': 1}).json()[0]
    ids = [m.id for m in db.scalars(select(Member).limit(2))]
    assert client.post(f'/api/classes/{session["id"]}/enrollments', headers=h,
                       params={'member_id': ids[0]}).status_code == 201
    full = client.post(f'/api/classes/{session["id"]}/enrollments', headers=h, params={'member_id': ids[1]})
    assert full.status_code == 409 and 'cupo' in full.json()['detail']


def test_rsw_4_1_4_cancel_notifies_staff_and_members(client, login, db):
    # A class of Centro, the branch of the advisor who checks the notice (ordered, so the
    # test does not depend on the physical order of the rows).
    session = db.scalar(select(ClassSession).where(ClassSession.status == ClassStatus.SCHEDULED,
                                                   ClassSession.day > today(), ClassSession.branch_id == 1)
                        .order_by(ClassSession.day, ClassSession.id).limit(1))
    messages_before = db.scalar(select(func.count(Message.id)))
    r = client.post(f'/api/classes/{session.id}/cancel', headers=login('encargado'),
                    json={'reason': 'Profesor enfermo'})
    assert r.json()['status'] == 'cancelled'
    assert db.scalar(select(func.count(Message.id))) == messages_before + (1 if session.enrollments else 0)
    titles = [n['title'] for n in client.get('/api/notifications', headers=login('asesor')).json()]
    assert any(t.startswith('Clase cancelada') for t in titles)


def test_rsw_14_1_2_teacher_takes_attendance_only_in_own_classes(client, login, db):
    h = login('profesora')
    mine = client.get('/api/classes', headers=h, params={'mine': True, 'since': (today() - timedelta(days=14))
                                                         .isoformat(), 'until': today().isoformat()}).json()
    assert mine and all(c['teacher_name'] == 'Valeria Romero' for c in mine)
    detail = client.get(f'/api/classes/{mine[0]["id"]}', headers=h).json()
    marks = [{'member_id': e['member_id'], 'attended': True} for e in detail['enrollments']]
    assert client.put(f'/api/classes/{mine[0]["id"]}/attendance', headers=h, json=marks).status_code == 200
    other = db.scalar(select(ClassSession).where(ClassSession.teacher_id != detail['teacher_id'],
                                                 ClassSession.day <= today()))
    assert client.put(f'/api/classes/{other.id}/attendance', headers=h, json=[]).status_code == 403


# ---- RU5: staff --------------------------------------------------------------------------
def test_rsw_5_1_4_shift_change_notifies_the_employee(client, login, db):
    h = login('encargado')
    employees = client.get('/api/employees', headers=h, params={'job': 'teacher'}).json()
    valeria = next(e for e in employees if e['full_name'] == 'Valeria Romero')
    r = client.put(f'/api/employees/{valeria["id"]}/shifts', headers=h,
                   json=[{'branch_id': 1, 'weekday': 1, 'start_time': '16:00', 'end_time': '21:00'}])
    assert len(r.json()['shifts']) == 1
    titles = [n['title'] for n in client.get('/api/notifications', headers=login('profesora')).json()]
    assert 'Cambiaron tus turnos' in titles


def test_rsw_5_1_5_work_days_and_hours(client, login):
    h = login('encargado')
    employee = client.get('/api/employees', headers=h).json()[0]
    r = client.post('/api/workdays', headers=h, json={'employee_id': employee['id'], 'branch_id': 1,
                                                      'day': today().isoformat(), 'check_in': '08:00',
                                                      'check_out': '12:30'})
    assert r.json()['hours'] == 4.5


def test_rsw_10_1_3_task_supervision(client, login):
    boss, staff = login('encargado'), login('asesor')
    me = client.get('/api/auth/me', headers=staff).json()
    task = client.post('/api/tasks', headers=boss, json={'title': 'Ordenar mancuernas', 'assigned_to_id': me['id'],
                                                         'branch_id': 1}).json()
    assert client.post(f'/api/tasks/{task["id"]}/supervise', headers=boss, json={}).status_code == 409
    assert client.post(f'/api/tasks/{task["id"]}/done', headers=staff).json()['status'] == 'done'
    done = client.post(f'/api/tasks/{task["id"]}/supervise', headers=boss, json={'note': 'Bien'}).json()
    assert done['status'] == 'supervised' and done['supervised_by'] == 'Rocío Benítez'


# ---- RU6: stock ------------------------------------------------------------------------
def test_rsw_6_1_2_sale_updates_stock(client, login, db):
    stock = db.scalar(select(Stock).where(Stock.branch_id == 1, Stock.quantity > 3))
    before = stock.quantity
    r = client.post('/api/stock/sales', headers=login('secretaria'),
                    json={'branch_id': 1, 'items': [{'product_id': stock.product_id, 'quantity': 2}]})
    assert r.status_code == 201
    db.refresh(stock)
    assert stock.quantity == before - 2
    too_many = client.post('/api/stock/sales', headers=login('secretaria'),
                           json={'branch_id': 1, 'items': [{'product_id': stock.product_id, 'quantity': 999}]})
    assert too_many.status_code == 409


def test_rsw_6_1_4_transfer_between_branches(client, login, db):
    origin = db.scalar(select(Stock).where(Stock.branch_id == 1, Stock.quantity >= 3))
    destination = db.scalar(select(Stock).where(Stock.branch_id == 2, Stock.product_id == origin.product_id))
    a, b = origin.quantity, destination.quantity
    r = client.post('/api/stock/transfers', headers=login('encargado'), json={
        'product_id': origin.product_id, 'from_branch_id': 1, 'to_branch_id': 2, 'quantity': 3})
    assert r.status_code == 201
    db.refresh(origin)
    db.refresh(destination)
    assert (origin.quantity, destination.quantity) == (a - 3, b + 3)


def test_rsw_6_1_5_stock_alerts(client, login):
    rows = client.get('/api/stock', headers=login('secretaria'), params={'only_alerts': True}).json()
    assert any(r['low'] for r in rows) and any(r['expiring'] for r in rows)


# ---- RU7: machines -----------------------------------------------------------------------
def test_rsw_7_1_2_incident_and_resolution(client, login, db):
    machine = db.scalar(select(Machine).where(Machine.code == 'LAP-05'))
    incident = client.post('/api/incidents', headers=login('asesor'), json={
        'machine_id': machine.id, 'description': 'Asiento flojo', 'out_of_service': True}).json()
    assert client.get(f'/api/machines/{machine.id}', headers=login('mantenimiento')).json()['machine']['status'] \
        == 'out_of_service'
    resolved = client.post(f'/api/incidents/{incident["id"]}/resolve', headers=login('mantenimiento'),
                           json={'resolution': 'Se ajustaron los tornillos'}).json()
    assert resolved['resolved']
    assert db.get(Machine, machine.id).status.value == 'operational'


def test_rsw_7_1_3_recurring_incidents_and_warranty_alerts(client, login):
    titles = [n['title'] for n in client.get('/api/notifications', headers=login('mantenimiento')).json()]
    assert any('incidencias en 90 días' in t for t in titles)
    assert any('garantía' in t for t in titles)


# ---- RU8 / RU13: reports and dashboard --------------------------------------------------------
def test_rsw_13_1_1_dashboard_compares_branches(client, login):
    data = client.get('/api/reports/dashboard', headers=login('gerencia')).json()
    assert {b['branch'] for b in data['branches']} == {'Centro', 'Laprida'}
    assert data['daily_checkins'] and data['income_by_month']
    scoped = client.get('/api/reports/dashboard', headers=login('encargado')).json()
    assert [b['branch'] for b in scoped['branches']] == ['Centro']


def test_rsw_8_1_3_every_report_exports_to_csv_and_pdf(client, login):
    h = login('gerencia')
    for kind in ('attendance', 'payments', 'debtors', 'sales', 'purchase_trends', 'transfers', 'classes',
                 'machines', 'staff', 'sales_by_branch', 'monthly_classes'):
        data = client.get(f'/api/reports/{kind}', headers=h).json()
        assert data['columns'], kind
        csv = client.get(f'/api/reports/{kind}', headers=h, params={'format': 'csv'})
        assert csv.headers['content-type'].startswith('text/csv')
        assert client.get(f'/api/reports/{kind}', headers=h, params={'format': 'pdf'}).content.startswith(b'%PDF')
    history = client.get('/api/reports/history', headers=h).json()
    assert len(history) >= 33


# ---- RU9 / RU11: messages and notifications -------------------------------------------------
def test_rsw_9_1_1_message_to_debtors_goes_to_the_outbox(client, login, db):
    r = client.post('/api/messages', headers=login('secretaria'), json={
        'channel': 'whatsapp', 'audience': 'members:overdue', 'subject': 'Recordatorio de cuota',
        'body': 'Tenés la cuota vencida.'})
    assert r.status_code == 201 and r.json()['status'] == 'simulated' and r.json()['recipients']


def test_rsw_11_1_1_alerts_are_created_once_per_day(client, login, db):
    client.get('/api/notifications', headers=login('secretaria'))
    count = db.scalar(select(func.count(Notification.id)))
    client.get('/api/notifications', headers=login('secretaria'))
    assert db.scalar(select(func.count(Notification.id))) == count
    notes = client.get('/api/notifications', headers=login('secretaria')).json()
    assert any('cuota vencida' in n['title'] for n in notes)
    client.post(f'/api/notifications/{notes[0]["id"]}/read', headers=login('secretaria'))
    unread = client.get('/api/notifications', headers=login('secretaria'), params={'unread_only': True}).json()
    assert notes[0]['id'] not in [n['id'] for n in unread]


def test_rnf_1_5_critical_actions_are_audited(client, login, db):
    client.post('/api/payments', headers=login('secretaria'), json={
        'member_id': debtor(db).id, 'period': today().isoformat(), 'method': 'cash', 'branch_id': 1})
    log = client.get('/api/audit', headers=login('gerencia'), params={'entity': 'payment'}).json()
    assert log['items'][0]['action'] == 'create' and log['items'][0]['user'] == 'Natalia Sosa'
