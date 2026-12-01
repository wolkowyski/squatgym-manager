"""Payments and monthly fees (RU3)."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, conflict, get_or_404, require
from ..models import Branch, Member, Payment, User
from ..schemas import AccountStatement, AccountStateOut, FeeStatusOut, Page, PaymentCreate, PaymentOut, PaymentVoid
from ..services import pdf
from ..services.account import Account
from ..services.fees import month_start, paid_periods
from ..services.formatting import fperiod, money

router = APIRouter(tags=['pagos'])
Reader = Annotated[User, Depends(require('payments.read'))]
Writer = Annotated[User, Depends(require('payments.write'))]
METHODS = {'cash': 'Efectivo', 'transfer': 'Transferencia', 'debit': 'Tarjeta de débito',
           'credit': 'Tarjeta de crédito', 'mercadopago': 'Mercado Pago'}


def payment_out(p: Payment) -> PaymentOut:
    return PaymentOut(id=p.id, member_id=p.member_id, member_name=f'{p.member.first_name} {p.member.last_name}',
                      period=p.period, amount=p.amount, method=p.method, paid_at=p.paid_at, branch=p.branch.name,
                      registered_by=p.registered_by.full_name, voided=p.voided, void_reason=p.void_reason,
                      transaction_id=p.transaction_id, authorization_code=p.authorization_code,
                      card_last4=p.card_last4)


def _query():
    return select(Payment).options(selectinload(Payment.member), selectinload(Payment.branch),
                                   selectinload(Payment.registered_by))


@router.post('/payments', response_model=PaymentOut, status_code=201)
def register_payment(body: PaymentCreate, db: DB, user: Writer):
    """RSW 3.1.1: amount, date and period. A period can be paid only once (unless voided)."""
    member = get_or_404(db, Member, body.member_id, 'Socio')
    get_or_404(db, Branch, body.branch_id, 'Sucursal')
    # Same lock as the online payment of the member portal, so both cannot pay the same period.
    db.execute(select(Member.id).where(Member.id == member.id).with_for_update())
    period = month_start(body.period)
    if period in paid_periods(db, [member.id])[member.id]:
        raise conflict(f'El período {fperiod(period)} ya está pago')
    payment = Payment(member_id=member.id, period=period, amount=body.amount or member.activity.monthly_fee,
                      method=body.method, paid_at=now(), branch_id=body.branch_id, registered_by_id=user.id)
    db.add(payment)
    try:
        db.flush()
    except IntegrityError:  # the same period was paid by a concurrent request
        db.rollback()
        raise conflict(f'El período {fperiod(period)} ya está pago') from None
    audit.record(db, user, 'create', 'payment', payment.id,
                 {'member_id': member.id, 'period': period, 'amount': payment.amount, 'method': body.method})
    db.commit()
    return payment_out(db.scalar(_query().where(Payment.id == payment.id)))


@router.get('/payments', response_model=Page[PaymentOut])
def list_payments(db: DB, _: Reader, member_id: int | None = None, branch_id: int | None = None,
                  since: date | None = None, until: date | None = None, include_voided: bool = True,
                  limit: Annotated[int, Query(le=500)] = 100, offset: int = 0):
    query = _query()
    if member_id:
        query = query.where(Payment.member_id == member_id)
    if branch_id:
        query = query.where(Payment.branch_id == branch_id)
    if since:
        query = query.where(func.date(Payment.paid_at) >= since)
    if until:
        query = query.where(func.date(Payment.paid_at) <= until)
    if not include_voided:
        query = query.where(Payment.voided.is_(False))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Payment.paid_at.desc()).limit(limit).offset(offset))
    return Page[PaymentOut](total=total, items=[payment_out(p) for p in rows])


@router.get('/members/{member_id}/account', response_model=AccountStatement)
def account_statement(member_id: int, db: DB, _: Reader):
    """RSW 3.1.2: payments made, pending fees and due dates."""
    member = get_or_404(db, Member, member_id, 'Socio')
    account = Account(member, paid_periods(db, [member.id])[member.id], today())
    payments = db.scalars(_query().where(Payment.member_id == member_id).order_by(Payment.period.desc(),
                                                                                  Payment.paid_at.desc()))
    return AccountStatement(member_id=member.id, member_name=f'{member.first_name} {member.last_name}',
                            monthly_fee=member.activity.monthly_fee, fees=FeeStatusOut(**account.fees.__dict__),
                            account_state=AccountStateOut(**account.summary()),
                            payments=[payment_out(p) for p in payments])


@router.post('/payments/{payment_id}/void', response_model=PaymentOut)
def void_payment(payment_id: int, body: PaymentVoid, db: DB,
                 user: Annotated[User, Depends(require('payments.void'))]):
    """RSW 3.1.4: corrections keep the original record and its history."""
    payment = get_or_404(db, Payment, payment_id, 'Pago')
    if payment.voided:
        raise conflict('El pago ya estaba anulado')
    payment.voided, payment.void_reason = True, body.reason
    audit.record(db, user, 'void', 'payment', payment.id, {'reason': body.reason})
    db.commit()
    return payment_out(db.scalar(_query().where(Payment.id == payment.id)))


@router.get('/payments/{payment_id}/receipt')
def receipt(payment_id: int, db: DB, _: Reader):
    """RSW 3.1.5: comprobante de pago en PDF."""
    p = db.scalar(_query().where(Payment.id == payment_id)) or get_or_404(db, Payment, payment_id, 'Pago')
    content = pdf.receipt(p.id, f'{p.member.first_name} {p.member.last_name}', p.member.dni, fperiod(p.period).title(),
                          money(p.amount), METHODS.get(p.method, p.method), p.paid_at, p.branch.name,
                          p.registered_by.full_name, p.voided)
    return Response(content, media_type='application/pdf',
                    headers={'Content-Disposition': f'inline; filename="comprobante-{p.id:06d}.pdf"'})
