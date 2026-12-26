"""API tests of the other use cases of the actor Alumno (2026 design): Consultar Plan
Contratado, Consultar Cronograma de Clases, Consultar Historial de Asistencia, Consultar
Notificaciones and Completar Declaración Jurada de Salud."""
from datetime import timedelta

from sqlalchemy import select

from app.db import today
from app.models import ClassSession, ClassStatus, Enrollment, HealthDeclaration, Member, User
from app.services.account import Account
from app.services.fees import paid_periods
from app.services.health import QUESTIONS

NO = {key: False for key in QUESTIONS}
DECLARATION = {'answers': NO, 'emergency_contact': 'Laura Gauna', 'emergency_phone': '362 4123456',
               'signature': 'Santiago Gauna', 'accepted': True}


def portal_member(db) -> Member:
    return db.get(Member, db.scalar(select(User.member_id).where(User.username == 'socio')))


def test_consultar_plan_contratado(client, login, db):
    member = portal_member(db)
    plan = client.get('/api/portal/plan', headers=login('socio')).json()
    assert plan['activity']['name'] == member.activity.name and plan['branch']['name'] == member.branch.name
    monday = today() - timedelta(days=today().weekday())
    expected = db.scalars(select(ClassSession.id).where(
        ClassSession.activity_id == member.activity_id, ClassSession.branch_id == member.branch_id,
        ClassSession.day.between(monday, monday + timedelta(days=6)),
        ClassSession.status != ClassStatus.CANCELLED)).all()
    assert plan['classes_per_week'] == len(expected)
    assert plan['health_declaration_until'] is None  # the demo member has not declared yet


def test_consultar_cronograma_only_shows_the_members_activity_and_branch(client, login, db):
    member = portal_member(db)
    h = login('socio')
    week = client.get('/api/portal/classes', headers=h).json()
    assert week and all(c['activity'] == member.activity.name for c in week)
    ids = [c['id'] for c in week]
    branches = set(db.scalars(select(ClassSession.branch_id).where(ClassSession.id.in_(ids))))
    assert branches == {member.branch_id}
    assert all(c['i_am_enrolled'] for c in week)  # the demo member takes every class of the activity
    last_week = client.get('/api/portal/classes', headers=h,
                           params={'week_of': str(today() - timedelta(days=7))}).json()
    assert last_week and {c['id'] for c in last_week}.isdisjoint(ids)
    assert client.get('/api/portal/classes', headers=login('secretaria')).status_code == 403


def test_consultar_historial_de_asistencia(client, login, db):
    member = portal_member(db)
    history = client.get('/api/portal/attendance', headers=login('socio')).json()
    assert history['visits'] and history['classes']
    attended = db.scalars(select(Enrollment.attended).join(ClassSession).where(
        Enrollment.member_id == member.id, ClassSession.day < today(),
        ClassSession.day >= today() - timedelta(days=90), ClassSession.status != ClassStatus.CANCELLED)).all()
    assert history['classes_attended'] == sum(1 for a in attended if a)
    assert history['classes_missed'] == sum(1 for a in attended if a is False)


def test_declaracion_jurada_validates_and_is_shown_to_the_front_desk(client, login, db):
    h = login('socio')
    form = client.get('/api/portal/health-declaration', headers=h).json()
    assert len(form['questions']) == len(QUESTIONS) and form['current'] is None

    missing = client.post('/api/portal/health-declaration', headers=h,
                          json={**DECLARATION, 'answers': {'heart': False}, 'accepted': False}).json()
    assert set(missing['detail']['fields']) == {'answers', 'accepted'}
    yes_without_details = client.post('/api/portal/health-declaration', headers=h,
                                      json={**DECLARATION, 'answers': {**NO, 'injuries': True}})
    assert yes_without_details.status_code == 422 and 'details' in yes_without_details.json()['detail']['fields']

    r = client.post('/api/portal/health-declaration', headers=h,
                    json={**DECLARATION, 'answers': {**NO, 'injuries': True}, 'details': 'Esguince de tobillo en 2025'})
    assert r.status_code == 201, r.text
    declared = r.json()
    assert declared['flagged'] == [QUESTIONS['injuries']] and not declared['expired']
    assert client.get('/api/portal/health-declaration', headers=h).json()['current']['id'] == declared['id']

    member = portal_member(db)
    detail = client.get(f'/api/members/{member.id}', headers=login('secretaria')).json()
    assert detail['health_declaration']['details'] == 'Esguince de tobillo en 2025'
    assert not any('declaración jurada' in w for w in detail['access']['warnings'])


def test_entry_control_warns_when_the_declaration_is_missing(client, login, db):
    declared = select(HealthDeclaration.member_id)
    member = db.scalar(select(Member).where(Member.id.not_in(declared), Member.status == 'active',
                                            Member.medical_certificate_until > today()).limit(1))
    r = client.post('/api/checkins', headers=login('asesor'),
                    json={'member_id': member.id, 'branch_id': member.branch_id})
    assert 'Falta la declaración jurada de salud' in r.json()['warnings']


def test_consultar_notificaciones_of_the_member(client, login, db):
    h = login('socio')
    notes = client.get('/api/notifications', headers=h).json()
    kinds = {n['kind'] for n in notes}
    assert {'fee_overdue', 'health_declaration'} <= kinds
    assert all(n['link'] in ('/', '/pagar', '/salud', '/cronograma') for n in notes)  # portal routes only
    # The staff alerts are not addressed to members.
    assert not any('socio(s)' in n['title'] for n in notes)

    # A cancelled class reaches the member in the portal.
    member = portal_member(db)
    upcoming = db.scalar(select(ClassSession).join(Enrollment).where(
        Enrollment.member_id == member.id, ClassSession.day > today(),
        ClassSession.status == ClassStatus.SCHEDULED).order_by(ClassSession.day).limit(1))
    client.post(f'/api/classes/{upcoming.id}/cancel', headers=login('encargado'), json={'reason': 'Feriado'})
    notes = client.get('/api/notifications', headers=h).json()
    assert any(n['kind'] == 'class_changed' and 'cancelada' in n['title'] for n in notes)

    # Preferences: the member can turn off the notices in the portal.
    assert client.put('/api/auth/preferences', headers=h, json={'email': False, 'in_app': False}).status_code == 200
    assert client.get('/api/notifications', headers=h).json() == []


def test_the_member_takes_and_leaves_a_place_in_a_class(client, login, db):
    h, member, manager = login('socio'), portal_member(db), login('encargado')
    day = today() + timedelta(days=3)
    new = {'activity_id': member.activity_id, 'branch_id': member.branch_id, 'room': 'Sala nueva',
           'day': day.isoformat(), 'start_time': '09:00', 'end_time': '10:00', 'capacity': 1}
    mine = client.post('/api/classes', headers=manager, json=new).json()[0]['id']
    other = client.post('/api/classes', headers=manager, json={**new, 'activity_id': 1, 'room': 'Otra'}).json()[0]['id']
    url = f'/api/portal/classes/{mine}/enrollment'

    r = client.post(url, headers=h)  # the demo member owes a month
    assert r.status_code == 409 and 'pagala' in r.json()['detail']
    for p in Account(member, paid_periods(db, [member.id])[member.id], today()).fees.overdue:
        client.post('/api/payments', headers=manager, json={'member_id': member.id, 'period': p.isoformat(),
                                                            'method': 'cash', 'branch_id': 1})

    def seen():
        week = client.get('/api/portal/classes', headers=h, params={'week_of': day.isoformat()}).json()
        return next((c['i_am_enrolled'], c['can_enroll'], c['enrolled']) for c in week if c['id'] == mine)
    assert seen() == (False, True, 0)
    assert client.post(url, headers=h).status_code == 204
    assert seen() == (True, False, 1)  # it had one place
    assert client.post(url, headers=h).status_code == 409
    assert client.delete(url, headers=h).status_code == 204
    assert seen() == (False, True, 0)
    # Only the classes of their activity and branch.
    assert client.post(f'/api/portal/classes/{other}/enrollment', headers=h).status_code == 404
