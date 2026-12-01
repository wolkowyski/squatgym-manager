"""Member portal, from the 2026 design (actor Alumno):
CU "Consultar Estado de Cuenta" and CU "Realizar Pago" with an electronic payment.

The step numbers in the comments are the ones of the use case description in the final
TPI2 (docs/diseno-2026): camino estándar and caminos alternativos 12.a and 12.b.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from .. import audit
from ..db import now, today
from ..deps import DB, conflict, not_found, require
from ..models import Member, MemberStatus, Payment, User
from ..schemas import AccountStateOut, FeeStatusOut, PortalAccount, PortalPaymentIn, PortalPaymentResult
from ..services import pdf
from ..services.account import Account
from ..services.fees import paid_periods
from ..services.formatting import fperiod, money
from ..services.gateway import Card, FinancialEntity, get_financial_entity
from .payments import METHODS, _query, payment_out

router = APIRouter(prefix='/portal', tags=['portal del socio'])
MemberUser = Annotated[User, Depends(require('portal.use'))]
Entity = Annotated[FinancialEntity, Depends(get_financial_entity)]


def _account(db, member: Member) -> Account:
    return Account(member, paid_periods(db, [member.id])[member.id], today())


def _own_member(db, user: User, lock: bool = False) -> Member:
    if user.member_id is None:
        raise not_found('Socio')
    if lock:
        # One payment at a time per member: a second request waits here and then sees the
        # periods already paid, so the same debt is never charged twice.
        return db.scalar(select(Member).where(Member.id == user.member_id).with_for_update())
    return db.get(Member, user.member_id)


@router.get('/account', response_model=PortalAccount)
def my_account(db: DB, user: MemberUser):
    """CU Consultar Estado de Cuenta: activities, amount due and state of the account."""
    member = _own_member(db, user)
    account = _account(db, member)
    payments = db.scalars(_query().where(Payment.member_id == member.id)
                          .order_by(Payment.period.desc(), Payment.paid_at.desc()).limit(24))
    return PortalAccount(member_name=f'{member.first_name} {member.last_name}', activity=member.activity.name,
                         monthly_fee=member.activity.monthly_fee, branch=member.branch.name,
                         fees=FeeStatusOut(**account.fees.__dict__), account_state=AccountStateOut(**account.summary()),
                         amount_due=account.amount_due, payments=[payment_out(p) for p in payments])


@router.post('/payments', response_model=PortalPaymentResult, status_code=201)
def pay(body: PortalPaymentIn, db: DB, user: MemberUser, entity: Entity):
    """CU Realizar Pago: pays every overdue fee in one electronic payment."""
    member = _own_member(db, user, lock=True)
    if member.status != MemberStatus.ACTIVE:
        raise conflict('Tu inscripción está dada de baja: acercate a la recepción')
    account = _account(db, member)  # step 3: the activities and the amount due
    periods = list(account.fees.overdue)
    if not periods:
        # The account is "Al día": there is no amount to pay (the screen says so too).
        raise conflict('Tu cuenta está al día: no hay deuda para pagar')

    card = Card(**body.card.model_dump())
    amount = account.amount_due
    months = ', '.join(fperiod(p) for p in periods)
    result = entity.charge(card, amount, f'SquatGym: cuota {months}')  # steps 11-12
    if result.invalid_fields:
        # Alternative 12.a: the entity says the card data is invalid; the member corrects it
        # (back to step 8). The fields say which data is wrong, never echoing the number.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            {'message': 'Los datos de la tarjeta son incorrectos: corregilos', 'fields': result.invalid_fields})
    if not result.approved:
        # Alternative 12.b: nothing is registered and the account keeps its state; the
        # member chooses the payment method again (back to step 5).
        audit.record(db, user, 'payment_rejected', 'member', member.id,
                     {'amount': amount, 'card_last4': card.last4, 'reason': result.reason})
        db.commit()
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                            f'El pago no pudo realizarse: {result.reason}. Elegí otro medio de pago o probá con otra tarjeta.')

    account.register_payment(periods)  # step 13: Cuenta registers it and its state evaluates it
    created = [Payment(member_id=member.id, period=p, amount=member.activity.monthly_fee, method=body.method,
                       paid_at=now(), branch_id=member.branch_id, registered_by_id=user.id,
                       transaction_id=result.transaction_id, authorization_code=result.authorization_code,
                       card_last4=card.last4) for p in periods]
    db.add_all(created)
    db.flush()
    audit.record(db, user, 'create', 'payment', created[0].id,
                 {'member_id': member.id, 'periods': periods, 'amount': amount, 'method': body.method,
                  'transaction_id': result.transaction_id, 'card_last4': card.last4})
    db.commit()
    rows = db.scalars(_query().where(Payment.id.in_([p.id for p in created])).order_by(Payment.period))
    return PortalPaymentResult(transaction_id=result.transaction_id, authorization_code=result.authorization_code,
                               amount=amount, card_last4=card.last4, payments=[payment_out(p) for p in rows],
                               account_state=AccountStateOut(**account.summary()))


@router.get('/payments/{payment_id}/receipt')
def my_receipt(payment_id: int, db: DB, user: MemberUser):
    """The receipt of a payment (step 14 shows the payment), only the member's own."""
    p = db.scalar(_query().where(Payment.id == payment_id, Payment.member_id == user.member_id))
    if p is None:
        raise not_found('Pago')
    extra = [('Transacción', p.transaction_id), ('Autorización', p.authorization_code),
             ('Tarjeta', f'terminada en {p.card_last4}')] if p.transaction_id else []
    content = pdf.receipt(p.id, f'{p.member.first_name} {p.member.last_name}', p.member.dni,
                          fperiod(p.period).title(), money(p.amount), METHODS.get(p.method, p.method), p.paid_at,
                          p.branch.name, p.registered_by.full_name, p.voided, extra=extra)
    return Response(content, media_type='application/pdf',
                    headers={'Content-Disposition': f'inline; filename="comprobante-{p.id:06d}.pdf"'})
