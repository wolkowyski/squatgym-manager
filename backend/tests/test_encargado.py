"""API tests of the use cases of the actor Encargado added by the 2026 design: Generar Pedido
de Reposición, Registrar Novedades and Controlar Asistencia de Profesores."""
from sqlalchemy import select

from app.models import (AuditLog, ClassSession, Employee, Product, RestockOrder, Role, Stock,
                        StockMovement, WorkDay)

CENTRO, LAPRIDA = 1, 2


def stock_of(db, product_id: int, branch_id: int) -> int:
    return db.scalar(select(Stock.quantity).where(Stock.product_id == product_id, Stock.branch_id == branch_id))


# ---- Generar Pedido de Reposición -------------------------------------------------------
def test_suggestions_are_the_products_under_their_minimum(client, login, db):
    rows = client.get('/api/restock/suggestions', headers=login('encargado'), params={'branch_id': CENTRO}).json()
    for row in rows:
        assert row['quantity'] <= row['min_stock']
        assert row['suggested'] == max(row['min_stock'] * 2 - row['quantity'], 1)
    low = [s for s in db.scalars(select(Stock).where(Stock.branch_id == CENTRO)) if s.quantity <= s.product.min_stock]
    assert {r['product_id'] for r in rows} == {s.product_id for s in low}


def test_restock_order_goes_into_stock_when_received(client, login, db):
    h = login('encargado')
    water = db.scalar(select(Product).where(Product.name == 'Agua mineral 500 ml'))
    before = stock_of(db, water.id, CENTRO)
    r = client.post('/api/restock/orders', headers=h, json={
        'branch_id': CENTRO, 'supplier': 'Distribuidora', 'items': [{'product_id': water.id, 'quantity': 20},
                                                                   {'product_id': water.id, 'quantity': 4}]})
    assert r.status_code == 201, r.text
    order = r.json()
    assert order['status'] == 'requested' and order['items'] == [
        {'product_id': water.id, 'product': water.name, 'quantity': 24}]  # same product twice adds up
    assert stock_of(db, water.id, CENTRO) == before  # nothing changes until it arrives

    received = client.post(f'/api/restock/orders/{order["id"]}/receive', headers=h).json()
    assert received['status'] == 'received' and received['closed_by']
    db.expire_all()
    assert stock_of(db, water.id, CENTRO) == before + 24
    assert db.scalar(select(StockMovement.quantity).where(StockMovement.reference == f'PR-{order["id"]}')) == 24
    assert client.post(f'/api/restock/orders/{order["id"]}/receive', headers=h).status_code == 409
    assert client.post(f'/api/restock/orders/{order["id"]}/cancel', headers=h).status_code == 409


def test_restock_permissions_and_branch(client, login, db):
    product = db.scalar(select(Product.id).limit(1))
    body = {'branch_id': LAPRIDA, 'items': [{'product_id': product, 'quantity': 1}]}
    assert client.post('/api/restock/orders', headers=login('secretaria'), json=body).status_code == 403
    assert client.post('/api/restock/orders', headers=login('encargado'), json=body).status_code == 403  # other branch
    assert client.post('/api/restock/orders', headers=login('gerencia'), json=body).status_code == 201
    pending = db.scalar(select(RestockOrder).where(RestockOrder.status == 'requested',
                                                   RestockOrder.branch_id == CENTRO))
    cancelled = client.post(f'/api/restock/orders/{pending.id}/cancel', headers=login('encargado')).json()
    assert cancelled['status'] == 'cancelled'


# ---- Registrar Novedades ----------------------------------------------------------------------
def test_registrar_novedad_reaches_the_front_desk(client, login, db):
    teacher = db.scalar(select(Employee).where(Employee.job == Role.TEACHER, Employee.branch_id == CENTRO).limit(1))
    session = db.scalar(select(ClassSession).where(ClassSession.teacher_id == teacher.id).limit(1))
    r = client.post('/api/logbook', headers=login('encargado'), json={
        'branch_id': CENTRO, 'kind': 'absence', 'description': 'No viene por enfermedad',
        'employee_id': teacher.id, 'class_session_id': session.id})
    assert r.status_code == 201, r.text
    entry = r.json()
    assert entry['employee_name'] == teacher.full_name and entry['class_label'].startswith(session.activity.name)
    notes = client.get('/api/notifications', headers=login('secretaria')).json()
    assert any(n['kind'] == 'logbook' and teacher.full_name in n['title'] for n in notes)

    listed = client.get('/api/logbook', headers=login('secretaria'), params={'kind': 'absence'}).json()
    assert listed[0]['id'] == entry['id'] and all(e['kind'] == 'absence' for e in listed)
    assert client.post('/api/logbook', headers=login('secretaria'), json={
        'branch_id': CENTRO, 'kind': 'other', 'description': 'Algo'}).status_code == 403
    assert client.get('/api/logbook', headers=login('asesor')).status_code == 403


# ---- Controlar Asistencia de Profesores ---------------------------------------------------------
def test_confirmar_o_corregir_jornadas(client, login, db):
    h = login('encargado')
    workday = db.scalar(select(WorkDay).join(Employee).where(
        Employee.job == Role.TEACHER, WorkDay.branch_id == CENTRO, WorkDay.confirmed_at.is_(None),
        WorkDay.check_out.is_not(None)).limit(1))
    confirmed = client.post(f'/api/workdays/{workday.id}/confirm', headers=h).json()
    assert confirmed['confirmed_by'] and confirmed['confirmed_at']

    r = client.patch(f'/api/workdays/{workday.id}', headers=h, json={'check_in': '08:15', 'notes': 'Llegó tarde'})
    assert r.status_code == 200 and r.json()['check_in'] == '08:15:00'
    log = db.scalar(select(AuditLog).where(AuditLog.entity == 'workday', AuditLog.action == 'update')
                    .order_by(AuditLog.id.desc()))
    assert log.detail['check_in']['after'] == '08:15:00' and log.detail['check_in']['before'] != '08:15:00'
    bad = client.patch(f'/api/workdays/{workday.id}', headers=h, json={'check_out': '07:00'})
    assert bad.status_code == 422

    assert client.post(f'/api/workdays/{workday.id}/confirm', headers=login('asesor')).status_code == 403
    other = db.scalar(select(WorkDay.id).where(WorkDay.branch_id == LAPRIDA).limit(1))
    assert client.post(f'/api/workdays/{other}/confirm', headers=h).status_code == 403
