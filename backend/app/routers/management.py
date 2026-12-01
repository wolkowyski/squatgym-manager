"""Use cases of the actor Encargado in the 2026 design that the 2025 ERS did not have:

- Generar Pedido de Reposición «extend» Consultar Stock del Kiosco (requisito 3.1.10b).
- Registrar Novedades (requisito 3.1.9): absences, incidents and shift changes.

The third one, Controlar Asistencia de Profesores (requisito 3.1.7), is in staff.py next to
the work days it confirms or corrects.
"""
from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now
from ..deps import DB, conflict, get_or_404, require
from ..models import (Branch, ClassSession, Employee, LogbookEntry, MovementKind, Product, RestockItem, RestockOrder,
                      RestockStatus, Role, Stock, StockMovement, User)
from ..schemas import (LogbookIn, LogbookOut, RestockItemOut, RestockOrderIn, RestockOrderOut, RestockSuggestion)
from ..services.formatting import fdate
from ..services.notifications import FRONT_DESK, notify
from .stock import _locked_stock

router = APIRouter(tags=['encargado'])
StockReader = Annotated[User, Depends(require('stock.read'))]
RestockWriter = Annotated[User, Depends(require('restock.write'))]
LogReader = Annotated[User, Depends(require('logbook.read'))]
LogWriter = Annotated[User, Depends(require('logbook.write'))]

KIND_LABEL = {'absence': 'Ausencia', 'incident': 'Incidente', 'shift_change': 'Cambio de turno', 'other': 'Novedad'}


def _own_branch(user: User, branch_id: int) -> None:
    """A branch manager works on their own branch; management works on both."""
    if user.role != Role.MANAGER and user.branch_id != branch_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Solo podés operar sobre tu sucursal')


# ---- Generar Pedido de Reposición ---------------------------------------------------------
def order_out(o: RestockOrder) -> RestockOrderOut:
    return RestockOrderOut(id=o.id, branch_id=o.branch_id, branch=o.branch.name, supplier=o.supplier, notes=o.notes,
                           status=o.status.value, created_at=o.created_at, created_by=o.created_by.full_name,
                           closed_at=o.closed_at, closed_by=o.closed_by.full_name if o.closed_by else None,
                           items=[RestockItemOut(product_id=i.product_id, product=i.product.name, quantity=i.quantity)
                                  for i in sorted(o.items, key=lambda i: i.product.name)],
                           units=sum(i.quantity for i in o.items))


def _load_order(db, order_id: int, lock: bool = False) -> RestockOrder:
    query = select(RestockOrder).where(RestockOrder.id == order_id).options(
        selectinload(RestockOrder.items).selectinload(RestockItem.product), selectinload(RestockOrder.branch),
        selectinload(RestockOrder.created_by), selectinload(RestockOrder.closed_by))
    query = query.execution_options(populate_existing=True)  # fresh data after a change in this session
    order = db.scalar(query.with_for_update(of=RestockOrder) if lock else query)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Pedido no encontrado')
    return order


@router.get('/restock/suggestions', response_model=list[RestockSuggestion])
def suggestions(branch_id: int, db: DB, _: StockReader):
    """The products at or under their minimum in the branch, with a suggested quantity that
    takes them back to twice the minimum."""
    rows = db.scalars(select(Stock).options(selectinload(Stock.product)).where(Stock.branch_id == branch_id))
    result = [RestockSuggestion(product_id=s.product_id, product=s.product.name, category=s.product.category,
                                quantity=s.quantity, min_stock=s.product.min_stock,
                                suggested=max(s.product.min_stock * 2 - s.quantity, 1))
              for s in rows if s.quantity <= s.product.min_stock]
    return sorted(result, key=lambda r: (r.category, r.product))


@router.get('/restock/orders', response_model=list[RestockOrderOut])
def list_orders(db: DB, _: StockReader, branch_id: int | None = None, status_: Annotated[
        str | None, Query(alias='status')] = None):
    query = select(RestockOrder).options(
        selectinload(RestockOrder.items).selectinload(RestockItem.product), selectinload(RestockOrder.branch),
        selectinload(RestockOrder.created_by), selectinload(RestockOrder.closed_by))
    if branch_id:
        query = query.where(RestockOrder.branch_id == branch_id)
    if status_:
        query = query.where(RestockOrder.status == RestockStatus(status_))
    return [order_out(o) for o in db.scalars(query.order_by(RestockOrder.created_at.desc()).limit(100))]


@router.post('/restock/orders', response_model=RestockOrderOut, status_code=201)
def create_order(body: RestockOrderIn, db: DB, user: RestockWriter):
    get_or_404(db, Branch, body.branch_id, 'Sucursal')
    _own_branch(user, body.branch_id)
    quantities: dict[int, int] = {}
    for item in body.items:  # the same product twice adds up
        get_or_404(db, Product, item.product_id, 'Producto')
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
    order = RestockOrder(branch_id=body.branch_id, supplier=body.supplier or None, notes=body.notes or None,
                         created_by_id=user.id,
                         items=[RestockItem(product_id=pid, quantity=q) for pid, q in quantities.items()])
    db.add(order)
    db.flush()
    audit.record(db, user, 'create', 'restock_order', order.id,
                 {'branch_id': body.branch_id, 'supplier': body.supplier, 'items': quantities})
    db.commit()
    return order_out(_load_order(db, order.id))


@router.post('/restock/orders/{order_id}/receive', response_model=RestockOrderOut)
def receive_order(order_id: int, db: DB, user: RestockWriter):
    """The goods arrived: the stock of each product goes up and the order is closed. The order
    row is locked, so receiving it twice at the same time only adds the stock once."""
    order = _load_order(db, order_id, lock=True)
    _own_branch(user, order.branch_id)
    if order.status != RestockStatus.REQUESTED:
        raise conflict('El pedido ya fue recibido o cancelado')
    for item in sorted(order.items, key=lambda i: i.product_id):
        stock = _locked_stock(db, item.product_id, order.branch_id)
        stock.quantity += item.quantity
        db.add(StockMovement(at=now(), kind=MovementKind.PURCHASE, product_id=item.product_id,
                             branch_id=order.branch_id, quantity=item.quantity, reference=f'PR-{order.id}',
                             user_id=user.id))
    order.status, order.closed_at, order.closed_by_id = RestockStatus.RECEIVED, now(), user.id
    audit.record(db, user, 'receive', 'restock_order', order.id, {'units': sum(i.quantity for i in order.items)})
    db.commit()
    return order_out(_load_order(db, order.id))


@router.post('/restock/orders/{order_id}/cancel', response_model=RestockOrderOut)
def cancel_order(order_id: int, db: DB, user: RestockWriter):
    order = _load_order(db, order_id, lock=True)
    _own_branch(user, order.branch_id)
    if order.status != RestockStatus.REQUESTED:
        raise conflict('El pedido ya fue recibido o cancelado')
    order.status, order.closed_at, order.closed_by_id = RestockStatus.CANCELLED, now(), user.id
    audit.record(db, user, 'cancel', 'restock_order', order.id, {})
    db.commit()
    return order_out(_load_order(db, order.id))


# ---- Registrar Novedades ------------------------------------------------------------------
def _class_label(s: ClassSession | None) -> str | None:
    return f'{s.activity.name} del {fdate(s.day)} a las {s.start_time:%H:%M}' if s else None


def entry_out(e: LogbookEntry) -> LogbookOut:
    return LogbookOut(id=e.id, at=e.at, branch=e.branch.name, kind=e.kind, description=e.description,
                      employee_name=e.employee.full_name if e.employee else None,
                      class_label=_class_label(e.class_session), created_by=e.created_by.full_name)


def _entries():
    return select(LogbookEntry).options(
        selectinload(LogbookEntry.branch), selectinload(LogbookEntry.employee), selectinload(LogbookEntry.created_by),
        selectinload(LogbookEntry.class_session).selectinload(ClassSession.activity))


@router.get('/logbook', response_model=list[LogbookOut])
def list_entries(db: DB, _: LogReader, branch_id: int | None = None, kind: str | None = None,
                 since: date | None = None, until: date | None = None,
                 limit: Annotated[int, Query(le=500)] = 100):
    query = _entries()
    if branch_id:
        query = query.where(LogbookEntry.branch_id == branch_id)
    if kind:
        query = query.where(LogbookEntry.kind == kind)
    if since:
        query = query.where(LogbookEntry.at >= datetime.combine(since, time.min))
    if until:
        query = query.where(LogbookEntry.at <= datetime.combine(until, time.max))
    return [entry_out(e) for e in db.scalars(query.order_by(LogbookEntry.at.desc()).limit(limit))]


@router.post('/logbook', response_model=LogbookOut, status_code=201)
def create_entry(body: LogbookIn, db: DB, user: LogWriter):
    get_or_404(db, Branch, body.branch_id, 'Sucursal')
    _own_branch(user, body.branch_id)
    if body.employee_id:
        get_or_404(db, Employee, body.employee_id, 'Empleado')
    session = get_or_404(db, ClassSession, body.class_session_id, 'Clase') if body.class_session_id else None
    if session and session.branch_id != body.branch_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La clase es de otra sucursal')
    entry = LogbookEntry(**body.model_dump(), at=now(), created_by_id=user.id)
    db.add(entry)
    db.flush()
    entry = db.scalar(_entries().where(LogbookEntry.id == entry.id))
    # The front desk of the branch hears about it (for example, to look for a substitute).
    title = f'{KIND_LABEL[entry.kind]}: {entry.employee.full_name if entry.employee else entry.description[:60]}'
    notify(db, 'logbook', title, body=' '.join(filter(None, [_class_label(session), entry.description])),
           link='/novedades', roles=FRONT_DESK, branch_id=entry.branch_id)
    audit.record(db, user, 'create', 'logbook', entry.id, body.model_dump())
    db.commit()
    return entry_out(entry)
