"""Cupones del kiosco (TPI 1 2026: "aplicar promociones", and the Cupones screen of the
prototype). The rules are here so the sale and the preview use the same ones."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..models import Coupon, StockMovement
from ..schemas import CouponOut
from .formatting import fdate

CENT = Decimal('0.01')


def uses(db: Session, coupon_ids: list[int]) -> dict[int, tuple[int, Decimal]]:
    """Sales that used each coupon and the total discounted."""
    if not coupon_ids:
        return {}
    rows = db.execute(select(StockMovement.coupon_id, func.count(func.distinct(StockMovement.reference)),
                             func.sum(StockMovement.discount))
                      .where(StockMovement.coupon_id.in_(coupon_ids)).group_by(StockMovement.coupon_id))
    return {cid: (n, total or Decimal(0)) for cid, n, total in rows}


def status(c: Coupon, used: int, today: date) -> str:
    if not c.active:
        return 'inactivo'
    if today < c.valid_from:
        return 'programado'
    if today > c.valid_until:
        return 'vencido'
    if c.max_uses is not None and used >= c.max_uses:
        return 'agotado'
    return 'vigente'


def why_not_usable(db: Session, c: Coupon | None, branch_id: int, today: date) -> str | None:
    """The reason the coupon cannot be applied to a sale today in this branch, or None."""
    if c is None:
        return 'No existe un cupón con ese código'
    used = uses(db, [c.id]).get(c.id, (0, 0))[0]
    state = status(c, used, today)
    if state == 'programado':
        return f'El cupón rige desde el {fdate(c.valid_from)}'
    if state == 'vencido':
        return f'El cupón venció el {fdate(c.valid_until)}'
    if state == 'agotado':
        return 'El cupón ya se usó todas las veces permitidas'
    if state == 'inactivo':
        return 'El cupón está desactivado'
    if c.branch_id is not None and c.branch_id != branch_id:
        return f'El cupón es solo para la sucursal {c.branch.name}'
    return None


def discount_for(c: Coupon, subtotal: Decimal) -> Decimal:
    """A percentage of the subtotal, or a fixed amount that never exceeds it."""
    if c.kind == 'percent':
        value = (subtotal * c.value / 100).quantize(CENT, ROUND_HALF_UP)
    else:
        value = c.value
    return min(value, subtotal)


def split(discount: Decimal, amounts: list[Decimal]) -> list[Decimal]:
    """Splits the discount among the lines of a sale in proportion to each line; the last
    line takes the rounding difference, so the shares always add up to the discount."""
    total = sum(amounts, Decimal(0))
    if not amounts or total == 0:
        return [Decimal(0)] * len(amounts)
    shares = [(discount * a / total).quantize(CENT, ROUND_HALF_UP) for a in amounts[:-1]]
    return [*shares, discount - sum(shares, Decimal(0))]


def listing(db: Session, today: date) -> list[CouponOut]:
    coupons = list(db.scalars(select(Coupon).options(selectinload(Coupon.branch)).order_by(Coupon.valid_until.desc())))
    used = uses(db, [c.id for c in coupons])
    result = []
    for c in coupons:
        n, discounted = used.get(c.id, (0, Decimal(0)))
        result.append(CouponOut(id=c.id, code=c.code, description=c.description, kind=c.kind, value=c.value,
                                valid_from=c.valid_from, valid_until=c.valid_until,
                                branch=c.branch.name if c.branch else None, max_uses=c.max_uses, uses=n,
                                discounted=discounted, active=c.active, status=status(c, n, today)))
    return result
