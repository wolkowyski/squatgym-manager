"""Kiosk coupons (TPI 1 2026): rules, the sale with a coupon and the reports."""
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db import today
from app.models import Coupon, Product, StockMovement
from app.services.coupons import discount_for, split

CENTRO, LAPRIDA = 1, 2


@pytest.mark.parametrize('amounts,discount', [
    ([Decimal('900'), Decimal('1800'), Decimal('2200')], Decimal('490')),
    ([Decimal('100'), Decimal('100'), Decimal('100')], Decimal('100')),  # 33.33 + 33.33 + 33.34
    ([Decimal('38000')], Decimal('2000')),
])
def test_split_always_adds_up_to_the_discount(amounts, discount):
    shares = split(discount, amounts)
    assert sum(shares) == discount and all(s >= 0 for s in shares)


def test_fixed_amount_never_exceeds_the_subtotal():
    coupon = Coupon(kind='amount', value=Decimal('2000'))
    assert discount_for(coupon, Decimal('900')) == Decimal('900')
    assert discount_for(Coupon(kind='percent', value=Decimal('10')), Decimal('1999')) == Decimal('199.90')


def sale(client, h, items, code=None, branch=CENTRO):
    return client.post('/api/stock/sales', headers=h, json={'branch_id': branch, 'coupon_code': code, 'items': items})


def test_sale_with_a_coupon_discounts_and_the_report_shows_it(client, login, db):
    h = login('secretaria')
    water, bar = (db.scalar(select(Product).where(Product.name == n))
                  for n in ('Agua mineral 500 ml', 'Barra proteica'))
    items = [{'product_id': water.id, 'quantity': 2}, {'product_id': bar.id, 'quantity': 1}]
    subtotal = water.price * 2 + bar.price
    check = client.get('/api/coupons/check', headers=h,
                       params={'code': 'bienvenida10', 'branch_id': CENTRO, 'subtotal': str(subtotal)}).json()
    assert Decimal(check['discount']) == subtotal / 10

    r = sale(client, h, items, ' bienvenida10 ')
    assert r.status_code == 201, r.text
    body = r.json()
    assert body['coupon_code'] == 'BIENVENIDA10'
    assert Decimal(body['subtotal']) == subtotal and Decimal(body['total']) == subtotal - subtotal / 10
    lines = db.scalars(select(StockMovement).where(StockMovement.reference == body['reference'])).all()
    assert sum(m.discount for m in lines) == subtotal / 10

    report = client.get('/api/reports/sales', headers=login('gerencia'),
                        params={'since': str(today()), 'until': str(today())}).json()
    assert 'Descuento' in report['columns']
    coupons = {c['code']: c for c in client.get('/api/coupons', headers=h).json()}
    assert coupons['BIENVENIDA10']['uses'] >= 1


def test_coupon_rules(client, login, db):
    h = login('secretaria')
    product = db.scalar(select(Product).where(Product.name == 'Proteína whey 1 kg'))
    items = [{'product_id': product.id, 'quantity': 1}]
    assert 'venció' in sale(client, h, items, 'VERANO25').json()['detail']
    assert 'rige desde' in sale(client, h, items, 'NAVIDAD15').json()['detail']
    assert 'No existe' in sale(client, h, items, 'NOEXISTE').json()['detail']
    assert 'solo para la sucursal Centro' in sale(client, h, items, 'SOCIO2000', LAPRIDA).json()['detail']
    r = sale(client, h, items, 'SOCIO2000')
    assert r.status_code == 201 and Decimal(r.json()['discount']) == Decimal('2000')

    # When the uses run out the coupon is "agotado".
    coupon = db.scalar(select(Coupon).where(Coupon.code == 'SOCIO2000'))
    coupon.max_uses = 1
    db.flush()
    assert 'todas las veces' in sale(client, h, items, 'SOCIO2000').json()['detail']


def test_creating_coupons(client, login):
    body = {'code': 'gym-2027', 'description': 'Promo de prueba', 'kind': 'percent', 'value': '20',
            'valid_from': str(today()), 'valid_until': str(today() + timedelta(days=30))}
    assert client.post('/api/coupons', headers=login('secretaria'), json=body).status_code == 403
    r = client.post('/api/coupons', headers=login('encargado'), json=body)
    assert r.status_code == 201 and r.json()['code'] == 'GYM-2027' and r.json()['status'] == 'vigente'
    assert client.post('/api/coupons', headers=login('encargado'), json=body).status_code == 409
    assert client.post('/api/coupons', headers=login('encargado'),
                       json={**body, 'code': 'OTRO-1', 'value': '120'}).status_code == 422
    off = client.patch(f'/api/coupons/{r.json()["id"]}', headers=login('encargado'), json={'active': False}).json()
    assert off['status'] == 'inactivo'
