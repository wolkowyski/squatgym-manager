"""Class planning (prototype 2026): exercise catalog, plans and their assignment to classes."""
from sqlalchemy import select

from app.db import today
from app.models import ClassPlan, ClassSession, ClassStatus, Employee, Exercise, User


def teacher_of(db, username: str) -> Employee:
    return db.get(Employee, db.scalar(select(User.employee_id).where(User.username == username)))


def test_catalog(client, login):
    h = login('profesora')
    catalog = client.get('/api/exercises', headers=h).json()
    assert len(catalog) >= 10 and all(e['active'] for e in catalog)
    r = client.post('/api/exercises', headers=h, json={'name': 'Mountain climbers', 'duration_min': 4, 'sets': 3,
                                                        'intensity': 'high'})
    assert r.status_code == 201
    assert client.post('/api/exercises', headers=h, json={'name': 'mountain climbers', 'duration_min': 4, 'sets': 3,
                                                           'intensity': 'high'}).status_code == 409
    retired = client.patch(f'/api/exercises/{r.json()["id"]}', headers=h, json={'active': False}).json()
    assert retired['active'] is False
    assert r.json()['id'] not in [e['id'] for e in client.get('/api/exercises', headers=h).json()]
    assert client.post('/api/exercises', headers=login('secretaria'), json={
        'name': 'Otro', 'duration_min': 4, 'sets': 3, 'intensity': 'low'}).status_code == 403


def test_teacher_creates_edits_and_assigns_their_plan(client, login, db):
    h = login('profesora')
    me = teacher_of(db, 'profesora')
    ex = list(db.scalars(select(Exercise).order_by(Exercise.id).limit(3)))
    items = [{'exercise_id': x.id, 'duration_min': x.duration_min, 'sets': x.sets, 'intensity': x.intensity}
             for x in ex]
    r = client.post('/api/plans', headers=h, json={'name': 'Zumba suave', 'items': items, 'teacher_id': 999})
    assert r.status_code == 201, r.text
    plan = r.json()
    assert plan['teacher_id'] == me.id  # a teacher always plans for themself
    assert [i['position'] for i in plan['items']] == [1, 2, 3]
    assert plan['total_minutes'] == sum(x.duration_min for x in ex)

    # Reorder and change a line (Planificación de clase: modificar).
    reordered = [{**items[2], 'sets': 5}, items[0]]
    edited = client.put(f'/api/plans/{plan["id"]}', headers=h,
                        json={'name': 'Zumba suave 2', 'items': reordered}).json()
    assert [i['exercise_id'] for i in edited['items']] == [ex[2].id, ex[0].id] and edited['items'][0]['sets'] == 5

    mine = db.scalar(select(ClassSession).where(ClassSession.teacher_id == me.id, ClassSession.day >= today(),
                                                ClassSession.status == ClassStatus.SCHEDULED).limit(1))
    assigned = client.put(f'/api/classes/{mine.id}/plan', headers=h, json={'plan_id': plan['id']}).json()
    assert assigned['plan_name'] == 'Zumba suave 2'
    # A plan used by upcoming classes cannot be deleted until it is removed from them.
    assert client.delete(f'/api/plans/{plan["id"]}', headers=h).status_code == 409
    client.put(f'/api/classes/{mine.id}/plan', headers=h, json={'plan_id': None})
    assert client.delete(f'/api/plans/{plan["id"]}', headers=h).status_code == 204


def test_a_teacher_only_touches_their_own_plans_and_classes(client, login, db):
    h = login('profesora')
    me = teacher_of(db, 'profesora')
    other_plan = db.scalar(select(ClassPlan).where(ClassPlan.teacher_id != me.id).limit(1))
    assert client.get(f'/api/plans/{other_plan.id}', headers=h).status_code == 403
    assert all(p['teacher_id'] == me.id for p in client.get('/api/plans', headers=h).json())
    other_class = db.scalar(select(ClassSession).where(ClassSession.teacher_id != me.id).limit(1))
    my_plan = db.scalar(select(ClassPlan).where(ClassPlan.teacher_id == me.id).limit(1))
    assert client.put(f'/api/classes/{other_class.id}/plan', headers=h,
                      json={'plan_id': my_plan.id}).status_code == 403

    # The branch manager sees every plan, but a plan must match the teacher of the class.
    manager = login('encargado')
    assert len(client.get('/api/plans', headers=manager).json()) >= 3
    assert client.put(f'/api/classes/{other_class.id}/plan', headers=manager,
                      json={'plan_id': my_plan.id}).status_code == 422


def test_members_see_the_plan_of_their_classes(client, login):
    week = client.get('/api/portal/classes', headers=login('socio')).json()
    assert week and all(c['plan_name'] == 'Cardio por intervalos' for c in week)
