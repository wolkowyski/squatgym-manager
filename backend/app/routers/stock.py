"""Products, stock, internal sales and transfers between branches (RU6)."""
import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, literal_column, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, conflict, get_or_404, require
from ..models import Branch, Coupon, Member, MovementKind, Product, Stock, StockMovement, User
from ..schemas import (CountIn, CountOut, CouponCheck, CouponIn, CouponOut, CouponUpdate, MovementOut, ProductIn,
                       ProductUpdate, PurchaseIn, SaleIn, SaleOut, SaleRow, SalesHistory, StockRow, TransferIn)
from ..services import coupons
from ..services.notifications import MANAGERS, notify

router = APIRouter(tags=['stock'])
Reader = Annotated[User, Depends(require('stock.read'))]
Writer = Annotated[User, Depends(require('stock.write'))]
PRODUCT_FIELDS = ['name', 'category', 'description', 'price', 'min_stock', 'perishable']


class ProductOut(ProductIn):
    id: int
    picture_id: int | None


def locked_stock(db: Session, product_id: int, branch_id: int) -> Stock:
    """Stock row locked until the end of the transaction (SELECT ... FOR UPDATE); created if missing."""
    row = select(Stock).where(Stock.product_id == product_id, Stock.branch_id == branch_id).with_for_update()
    stock = db.scalar(row)
    if stock is None:  # another request may be creating it too: whoever arrives second finds it made
        new = insert(Stock).values(product_id=product_id, branch_id=branch_id, quantity=0)
        db.execute(new.on_conflict_do_nothing())
        stock = db.scalar(row)
    return stock


def add_units(stock: Stock, quantity: int, expires_on: date | None) -> None:
    """The stock keeps its nearest expiry date; the one of units that already ran out does not count."""
    dates = [d for d in (stock.expires_on if stock.quantity else None, expires_on) if d]
    stock.quantity += quantity
    stock.expires_on = min(dates, default=None)


def movement_out(m: StockMovement, members: dict[int, str] | None = None) -> MovementOut:
    return MovementOut(id=m.id, at=m.at, kind=m.kind, product=m.product.name, branch=m.branch.name,
                       quantity=m.quantity, unit_price=m.unit_price,
                       member_name=(members or {}).get(m.member_id) if m.member_id else None,
                       reference=m.reference, user=m.user.full_name, discount=m.discount, method=m.method)


def _movements(db: Session, ids: list[int]) -> list[MovementOut]:
    rows = list(db.scalars(select(StockMovement).where(StockMovement.id.in_(ids))
                           .options(selectinload(StockMovement.product), selectinload(StockMovement.branch),
                                    selectinload(StockMovement.user)).order_by(StockMovement.id)))
    member_ids = {m.member_id for m in rows if m.member_id}
    names = {m.id: f'{m.first_name} {m.last_name}'
             for m in db.scalars(select(Member).where(Member.id.in_(member_ids)))} if member_ids else {}
    return [movement_out(m, names) for m in rows]


# ---- products ---------------------------------------------------------------
@router.get('/products', response_model=list[ProductOut])
def list_products(db: DB, _: Reader):
    return [ProductOut.model_validate(p, from_attributes=True)
            for p in db.scalars(select(Product).order_by(Product.category, Product.name))]


@router.post('/products', response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, db: DB, user: Writer):
    if db.scalar(select(Product.id).where(func.lower(Product.name) == body.name.lower())):
        raise conflict('Ya existe un producto con ese nombre')
    product = Product(**body.model_dump())
    db.add(product)
    db.flush()
    audit.record(db, user, 'create', 'product', product.id, audit.snapshot(product, PRODUCT_FIELDS))
    db.commit()
    return ProductOut.model_validate(product, from_attributes=True)


@router.patch('/products/{product_id}', response_model=ProductOut)
def update_product(product_id: int, body: ProductUpdate, db: DB, user: Writer):
    product = get_or_404(db, Product, product_id, 'el producto')
    before = audit.snapshot(product, PRODUCT_FIELDS)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    audit.record(db, user, 'update', 'product', product.id, audit.diff(before, audit.snapshot(product, PRODUCT_FIELDS)))
    db.commit()
    return ProductOut.model_validate(product, from_attributes=True)


# ---- stock ------------------------------------------------------------------
@router.get('/stock', response_model=list[StockRow])
def stock_table(db: DB, _: Reader, branch_id: int | None = None, only_alerts: bool = False):
    """RSW 6.1.5: flags low stock and products that expire within 30 days."""
    query = select(Stock).options(selectinload(Stock.product), selectinload(Stock.branch))
    if branch_id:
        query = query.where(Stock.branch_id == branch_id)
    limit_day = today() + timedelta(days=30)
    rows = []
    for s in db.scalars(query):
        low = s.quantity <= s.product.min_stock
        expiring = bool(s.expires_on and s.quantity > 0 and s.expires_on <= limit_day)
        if only_alerts and not (low or expiring):
            continue
        rows.append(StockRow(product_id=s.product_id, product=s.product.name, category=s.product.category,
                             picture_id=s.product.picture_id,
                             price=s.product.price, min_stock=s.product.min_stock, branch_id=s.branch_id,
                             branch=s.branch.name, quantity=s.quantity, expires_on=s.expires_on, low=low,
                             expiring=expiring))
    return sorted(rows, key=lambda r: (r.category, r.product, r.branch_id))


@router.post('/stock/purchases', response_model=list[MovementOut], status_code=201)
def purchase(body: PurchaseIn, db: DB, user: Writer):
    """Ingreso de mercadería (RSW 6.1.1)."""
    product = get_or_404(db, Product, body.product_id, 'el producto')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    stock = locked_stock(db, product.id, body.branch_id)
    add_units(stock, body.quantity, body.expires_on)
    movement = StockMovement(at=now(), kind=MovementKind.PURCHASE, product_id=product.id, branch_id=body.branch_id,
                             quantity=body.quantity, user_id=user.id)
    db.add(movement)
    db.flush()
    audit.record(db, user, 'purchase', 'stock', product.id, body.model_dump())
    db.commit()
    return _movements(db, [movement.id])


@router.post('/stock/sales', response_model=SaleOut, status_code=201)
def sell(body: SaleIn, db: DB, user: Annotated[User, Depends(require('stock.sell'))]):
    """RSW 6.1.2 / 6.1.3: internal sale; the stock is updated in the same transaction."""
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    if body.member_id:
        get_or_404(db, Member, body.member_id, 'el socio')
    reference = f'V-{now():%Y%m%d}-{secrets.token_hex(3).upper()}'
    coupon = None
    if body.coupon_code:
        # Locked so two sales cannot both take the last use of a limited coupon.
        coupon = db.scalar(select(Coupon).where(Coupon.code == body.coupon_code).with_for_update())
        problem = coupons.why_not_usable(db, coupon, body.branch_id, today())
        if problem:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    total = Decimal('0')
    lines: list[StockMovement] = []
    # Lock rows in product order so two sales with the same products cannot deadlock.
    for item in sorted(body.items, key=lambda i: i.product_id):
        product = get_or_404(db, Product, item.product_id, 'el producto')
        stock = locked_stock(db, product.id, body.branch_id)
        if stock.quantity < item.quantity:
            db.rollback()
            raise conflict(f'Stock insuficiente de {product.name}: hay {stock.quantity}')
        stock.quantity -= item.quantity
        movement = StockMovement(at=now(), kind=MovementKind.SALE, product_id=product.id, branch_id=body.branch_id,
                                 quantity=-item.quantity, unit_price=product.price, member_id=body.member_id,
                                 reference=reference, user_id=user.id, method=body.method)
        db.add(movement)
        lines.append(movement)
        total += product.price * item.quantity
    discount = Decimal('0')
    if coupon:
        discount = coupons.discount_for(coupon, total)
        shares = coupons.split(discount, [-m.quantity * m.unit_price for m in lines])
        for movement, share in zip(lines, shares, strict=True):
            movement.coupon_id, movement.discount = coupon.id, share
    db.flush()
    audit.record(db, user, 'sale', 'stock', None, {'reference': reference, 'total': total - discount,
                                                    'method': body.method,
                                                    'coupon': coupon.code if coupon else None, 'discount': discount,
                                                    'items': [i.model_dump() for i in body.items]})
    db.commit()
    return SaleOut(reference=reference, subtotal=total, discount=discount, coupon_code=coupon.code if coupon else None,
                   total=total - discount, movements=_movements(db, [m.id for m in lines]))


@router.post('/stock/counts', response_model=CountOut, status_code=201)
def count_stock(body: CountIn, db: DB, user: Writer):
    """TPI 1 2026, "detectar y notificar inconsistencias entre el stock registrado y el stock real": whoever counts
    the shelf fixes the units, and the managers of the branch hear of the difference."""
    product = get_or_404(db, Product, body.product_id, 'el producto')
    branch = get_or_404(db, Branch, body.branch_id, 'la sucursal')
    stock = locked_stock(db, product.id, branch.id)
    expected, difference = stock.quantity, body.counted - stock.quantity
    if difference:
        stock.quantity = body.counted
        db.add(StockMovement(at=now(), kind=MovementKind.ADJUSTMENT, product_id=product.id, branch_id=branch.id,
                             quantity=difference, reference=body.reason or None, user_id=user.id))
        what = f'Faltan {-difference}' if difference < 0 else f'Sobran {difference}'
        notify(db, 'stock_difference', f'{what} de {product.name} en {branch.name}', link='/stock', roles=MANAGERS,
               branch_id=branch.id, body=f'{user.full_name} contó {body.counted} y el sistema tenía {expected}.'
                                         + (f' Motivo: {body.reason}.' if body.reason else ''))
    audit.record(db, user, 'count', 'stock', product.id, {**body.model_dump(), 'expected': expected})
    db.commit()
    return CountOut(product=product.name, quantity=body.counted, difference=difference)


SHIFTS = {'morning': (0, 15), 'afternoon': (15, 24)}  # interview 1: open from 7 to 23, in shifts of 8 hours


@router.get('/stock/sales', response_model=SalesHistory)
def sales_history(db: DB, _: Reader, branch_id: int | None = None, since: date | None = None,
                  until: date | None = None, shift: Literal['morning', 'afternoon'] | None = None,
                  limit: Annotated[int, Query(le=1000)] = 300):
    """TPI 1 2026, "revisar el historial de ventas por turno o por día". One row for each sale; without dates, today."""
    m = StockMovement
    day, buyer = func.date(m.at), Member.first_name + ' ' + Member.last_name
    units = func.sum(-m.quantity)
    total = func.sum(-m.quantity * m.unit_price - func.coalesce(m.discount, 0))
    products = func.string_agg(Product.name + ' × ' + cast(-m.quantity, String),
                               aggregate_order_by(literal_column("', '"), Product.name))
    query = (select(m.reference, func.min(m.at), Branch.name, products, units, buyer, User.full_name, m.method, total)
             .join(Product, m.product_id == Product.id).join(Branch, m.branch_id == Branch.id)
             .join(User, m.user_id == User.id).outerjoin(Member, m.member_id == Member.id)
             .where(m.kind == MovementKind.SALE, day >= (since or today()), day <= (until or today()))
             .group_by(m.reference, Branch.id, Member.id, User.id, m.method).order_by(func.min(m.at).desc()))
    if branch_id:
        query = query.where(m.branch_id == branch_id)
    if shift:
        first, last = SHIFTS[shift]
        hour = func.extract('hour', m.at)
        query = query.where(hour >= first, hour < last)
    rows = [SaleRow(**dict(zip(SaleRow.model_fields, row, strict=True))) for row in db.execute(query)]
    by_method: dict[str, Decimal] = {}
    for row in rows:
        by_method[row.method or 'unknown'] = by_method.get(row.method or 'unknown', Decimal('0')) + row.total
    return SalesHistory(count=len(rows), total=sum((r.total for r in rows), Decimal('0')), by_method=by_method,
                        items=rows[:limit])


# ---- coupons (TPI 1 2026) -------------------------------------------------------
CouponWriter = Annotated[User, Depends(require('coupons.write'))]


@router.get('/coupons', response_model=list[CouponOut])
def list_coupons(db: DB, _: Reader):
    return coupons.listing(db, today())


@router.get('/coupons/check', response_model=CouponCheck)
def check_coupon(code: str, branch_id: int, subtotal: Decimal, db: DB,
                 _: Annotated[User, Depends(require('stock.sell'))]):
    """Preview of the discount before the sale (the sale checks it again)."""
    coupon = db.scalar(select(Coupon).where(Coupon.code == code.strip().upper()))
    problem = coupons.why_not_usable(db, coupon, branch_id, today())
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    discount = coupons.discount_for(coupon, subtotal)
    return CouponCheck(code=coupon.code, description=coupon.description, discount=discount, total=subtotal - discount)


@router.post('/coupons', response_model=CouponOut, status_code=201)
def create_coupon(body: CouponIn, db: DB, user: CouponWriter):
    if body.valid_until < body.valid_from:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La fecha de fin es anterior a la de inicio')
    if body.kind == 'percent' and body.value > 100:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'El porcentaje no puede superar 100')
    if body.branch_id:
        get_or_404(db, Branch, body.branch_id, 'la sucursal')
    if db.scalar(select(Coupon.id).where(Coupon.code == body.code)):
        raise conflict(f'Ya existe un cupón con el código {body.code}')
    coupon = Coupon(**body.model_dump(), created_by_id=user.id)
    db.add(coupon)
    db.flush()
    audit.record(db, user, 'create', 'coupon', coupon.id, body.model_dump())
    db.commit()
    return next(c for c in coupons.listing(db, today()) if c.id == coupon.id)


@router.patch('/coupons/{coupon_id}', response_model=CouponOut)
def update_coupon(coupon_id: int, body: CouponUpdate, db: DB, user: CouponWriter):
    coupon = get_or_404(db, Coupon, coupon_id, 'el cupón')
    changes = body.model_dump(exclude_unset=True)
    if changes.get('valid_until') and changes['valid_until'] < coupon.valid_from:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La fecha de fin es anterior a la de inicio')
    for key, value in changes.items():
        setattr(coupon, key, value)
    audit.record(db, user, 'update', 'coupon', coupon.id, changes)
    db.commit()
    return next(c for c in coupons.listing(db, today()) if c.id == coupon.id)


@router.post('/stock/transfers', response_model=list[MovementOut], status_code=201)
def transfer(body: TransferIn, db: DB, user: Writer):
    """RSW 6.1.4: origin, destination and who did it."""
    if body.from_branch_id == body.to_branch_id:
        raise conflict('El origen y el destino deben ser sucursales distintas')
    product = get_or_404(db, Product, body.product_id, 'el producto')
    for branch_id in (body.from_branch_id, body.to_branch_id):
        get_or_404(db, Branch, branch_id, 'la sucursal')
    # Always lock in branch id order (deadlock-free with transfers in the other direction).
    first, second = sorted([body.from_branch_id, body.to_branch_id])
    locked = {first: locked_stock(db, product.id, first), second: locked_stock(db, product.id, second)}
    origin, destination = locked[body.from_branch_id], locked[body.to_branch_id]
    if origin.quantity < body.quantity:
        db.rollback()
        raise conflict(f'Stock insuficiente de {product.name} en el origen: hay {origin.quantity}')
    origin.quantity -= body.quantity
    add_units(destination, body.quantity, origin.expires_on)
    reference = f'T-{now():%Y%m%d}-{secrets.token_hex(3).upper()}'
    moves = [StockMovement(at=now(), kind=MovementKind.TRANSFER_OUT, product_id=product.id,
                           branch_id=body.from_branch_id, quantity=-body.quantity, reference=reference,
                           user_id=user.id),
             StockMovement(at=now(), kind=MovementKind.TRANSFER_IN, product_id=product.id,
                           branch_id=body.to_branch_id, quantity=body.quantity, reference=reference, user_id=user.id)]
    db.add_all(moves)
    db.flush()
    audit.record(db, user, 'transfer', 'stock', product.id, {**body.model_dump(), 'reference': reference})
    db.commit()
    return _movements(db, [m.id for m in moves])


@router.get('/stock/movements', response_model=list[MovementOut])
def movements(db: DB, _: Reader, branch_id: int | None = None, product_id: int | None = None,
              kind: MovementKind | None = None, since: date | None = None, until: date | None = None,
              limit: Annotated[int, Query(le=1000)] = 200):
    """RSW 6.1.6: history of stock movements and sales."""
    query = select(StockMovement.id)
    if branch_id:
        query = query.where(StockMovement.branch_id == branch_id)
    if product_id:
        query = query.where(StockMovement.product_id == product_id)
    if kind:
        query = query.where(StockMovement.kind == kind)
    if since:
        query = query.where(func.date(StockMovement.at) >= since)
    if until:
        query = query.where(func.date(StockMovement.at) <= until)
    ids = list(db.scalars(query.order_by(StockMovement.at.desc()).limit(limit)))
    return sorted(_movements(db, ids), key=lambda m: m.at, reverse=True)
