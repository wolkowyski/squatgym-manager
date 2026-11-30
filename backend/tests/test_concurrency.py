"""RNF 1.4: concurrent users. These tests use real sessions and commits (no rollback
fixture) to check the row locks and the unique index under concurrent requests."""
import threading
from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import AuditLog, Member, Payment, Product, Stock, StockMovement
from app.seed import DEMO_PASSWORD


@pytest.fixture
def real_client(engine):
    """Client without the rollback override: each request uses its own session and commits."""
    app.dependency_overrides.clear()
    return TestClient(app)


def token(client, username):
    r = client.post('/api/auth/token', data={'username': username, 'password': DEMO_PASSWORD})
    return {'Authorization': f'Bearer {r.json()["access_token"]}'}


def run_together(*calls):
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)

    def worker(i, call):
        barrier.wait()
        results[i] = call()

    threads = [threading.Thread(target=worker, args=(i, c)) for i, c in enumerate(calls)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def test_two_sales_of_the_last_unit(engine, real_client):
    with Session(engine) as db:
        product = Product(name='Producto de prueba concurrente', category='other', price=Decimal('100'))
        db.add(product)
        db.flush()
        db.add(Stock(product_id=product.id, branch_id=1, quantity=1))
        db.commit()
        product_id = product.id
    headers = [token(real_client, 'secretaria'), token(real_client, 'encargado')]
    try:
        sale = {'branch_id': 1, 'items': [{'product_id': product_id, 'quantity': 1}]}
        results = run_together(*[lambda h=h: real_client.post('/api/stock/sales', json=sale, headers=h)
                                 for h in headers])
        assert sorted(r.status_code for r in results) == [201, 409]
        with Session(engine) as db:
            assert db.scalar(select(Stock.quantity).where(Stock.product_id == product_id)) == 0
    finally:
        with Session(engine) as db:
            db.execute(delete(StockMovement).where(StockMovement.product_id == product_id))
            db.execute(delete(Stock).where(Stock.product_id == product_id))
            db.execute(delete(Product).where(Product.id == product_id))
            db.execute(delete(AuditLog).where(AuditLog.action == 'sale'))
            db.commit()


def test_double_submit_of_the_same_payment(engine, real_client):
    with Session(engine) as db:
        member = db.scalar(select(Member).order_by(Member.id.desc()))
        period = date(2099, 1, 1)
        member_id = member.id
    body = {'member_id': member_id, 'period': period.isoformat(), 'method': 'cash', 'branch_id': 1}
    h = token(real_client, 'secretaria')
    try:
        results = run_together(*[lambda: real_client.post('/api/payments', json=body, headers=h)] * 3)
        assert sorted(r.status_code for r in results) == [201, 409, 409]
        with Session(engine) as db:
            assert len(db.scalars(select(Payment).where(Payment.member_id == member_id,
                                                        Payment.period == period)).all()) == 1
    finally:
        with Session(engine) as db:
            db.execute(delete(Payment).where(Payment.member_id == member_id, Payment.period == period))
            db.execute(delete(AuditLog).where(AuditLog.entity == 'payment', AuditLog.at >= datetime(2000, 1, 1),
                                              AuditLog.detail['period'].as_string() == period.isoformat()))
            db.commit()
