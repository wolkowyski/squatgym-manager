"""The two reports designed as layouts (with their Warnier diagram) in the TPI 1 of
Diseño de Sistemas 2026: sales per branch and the classes of a period."""
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.db import today
from app.models import ClassSession, ClassStatus, MovementKind, StockMovement


def amount(text: str) -> Decimal:
    return Decimal(text.replace('$', '').replace('.', '').replace(',', '.').strip())


def test_sales_by_branch_groups_and_adds_up(client, login, db):
    since = today() - timedelta(days=30)
    report = client.get('/api/reports/sales_by_branch', headers=login('gerencia'),
                        params={'since': str(since), 'until': str(today())}).json()
    assert report['columns'][:3] == ['Sucursal', 'Tipo de producto', 'Producto']
    lines = [r for i, r in enumerate(report['rows']) if i not in report['emphasis']]
    subtotals = [report['rows'][i] for i in report['emphasis']]
    assert any(r[0] == 'Total Centro' for r in subtotals) and any(r[1].startswith('Total ') for r in subtotals)
    # The general total is what was charged, with the coupons discounted.
    expected = db.scalar(select(func.sum(-StockMovement.quantity * StockMovement.unit_price
                                         - func.coalesce(StockMovement.discount, 0)))
                         .where(StockMovement.kind == MovementKind.SALE,
                                func.date(StockMovement.at).between(since, today())))
    assert amount(report['totals'][5]) == expected
    assert sum(amount(r[5]) for r in lines) == expected
    assert report['totals'][4] == sum(r[4] for r in lines)


def test_monthly_classes_counts_the_classes_given(client, login, db):
    since, until = today() - timedelta(days=27), today()
    report = client.get('/api/reports/monthly_classes', headers=login('gerencia'),
                        params={'since': str(since), 'until': str(until)}).json()
    given = db.scalar(select(func.count(ClassSession.id)).where(
        ClassSession.day.between(since, until), ClassSession.status != ClassStatus.CANCELLED))
    assert report['totals'][5] == given
    zumba = next(r for r in report['rows'] if r[0] == 'Zumba' and r[1] == 'Centro')
    assert zumba[2] == 2 and zumba[3] == 'lun, mié' and zumba[4] == 'Valeria Romero'
