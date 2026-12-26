"""Member portal, from the 2026 design (actor Alumno): every use case of the actor.

- Consultar Estado de Cuenta and Realizar Pago (the use case realized in the TPI 2).
- Consultar Plan Contratado, Consultar Cronograma de Clases, Consultar Historial de
  Asistencia and Completar Declaración Jurada de Salud.
- Consultar Notificaciones and its preferences use the common endpoints
  (/notifications and /auth/preferences), which every user has.

The step numbers in the comments are the ones of the use case description in the final
TPI2 (docs/diseno-2026): camino estándar and caminos alternativos 12.a and 12.b.
"""
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, conflict, not_found, require
from ..models import (CheckIn, ClassSession, ClassStatus, Enrollment, HealthDeclaration, Member, MemberStatus, Payment,
                      User)
from ..schemas import (AccessOut, AccountStateOut, ActivityOut, BranchOut, FeeStatusOut, HealthDeclarationIn,
                       HealthDeclarationOut, HealthForm, HealthQuestion, PortalAccount, PortalAttendance, PortalClass,
                       PortalClassAttendance, PortalPaymentIn, PortalPaymentResult, PortalPlan, PortalVisit)
from ..services import health
from ..services.access import check_access
from ..services.account import Account
from ..services.fees import month_start, paid_periods
from ..services.formatting import fperiod
from ..services.gateway import Card, FinancialEntity, get_financial_entity
from .classes import enroll_member, load_class, unenroll_member
from .payments import payment_out, payment_query, receipt_pdf

router = APIRouter(prefix='/portal', tags=['portal del socio'])
MemberUser = Annotated[User, Depends(require('portal.use'))]
Entity = Annotated[FinancialEntity, Depends(get_financial_entity)]


def _account(db, member: Member) -> Account:
    return Account(member, paid_periods(db, [member.id])[member.id], today())


def _own_member(db, user: User, lock: bool = False) -> Member:
    if user.member_id is None:
        raise not_found('el socio')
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
    payments = db.scalars(payment_query().where(Payment.member_id == member.id)
                          .order_by(Payment.period.desc(), Payment.paid_at.desc()).limit(24))
    access = check_access(member, account, today(), health.latest_dates(db, [member.id]).get(member.id))
    return PortalAccount(member_id=member.id, member_name=f'{member.first_name} {member.last_name}', dni=member.dni,
                         joined_on=member.joined_on, access=AccessOut(**access.__dict__), months=account.months(),
                         activity=member.activity.name,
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
                            {'message': 'Los datos de la tarjeta son incorrectos: corregilos',
                             'fields': result.invalid_fields})
    if not result.approved:
        # Alternative 12.b: nothing is registered and the account keeps its state; the
        # member chooses the payment method again (back to step 5).
        audit.record(db, user, 'payment_rejected', 'member', member.id,
                     {'amount': amount, 'card_last4': card.last4, 'reason': result.reason})
        db.commit()
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                            f'El pago no pudo realizarse: {result.reason}. '
                            'Elegí otro medio de pago o probá con otra tarjeta.')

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
    rows = db.scalars(payment_query().where(Payment.id.in_([p.id for p in created])).order_by(Payment.period))
    return PortalPaymentResult(transaction_id=result.transaction_id, authorization_code=result.authorization_code,
                               amount=amount, card_last4=card.last4, payments=[payment_out(p) for p in rows],
                               account_state=AccountStateOut(**account.summary()))


@router.get('/payments/{payment_id}/receipt')
def my_receipt(payment_id: int, db: DB, user: MemberUser):
    """The receipt of a payment (step 14 shows the payment), only the member's own."""
    payment = db.scalar(payment_query().where(Payment.id == payment_id, Payment.member_id == user.member_id))
    if payment is None:
        raise not_found('el pago')
    return receipt_pdf(payment)


# ---- other use cases of the actor Alumno ----------------------------------------------
def _week(day: date) -> tuple[date, date]:
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


@router.get('/plan', response_model=PortalPlan)
def my_plan(db: DB, user: MemberUser):
    """CU Consultar Plan Contratado: the activity, its fee and what the member has up to date."""
    member = _own_member(db, user)
    account = _account(db, member)
    monday, sunday = _week(today())
    per_week = db.scalar(select(func.count(ClassSession.id)).where(
        ClassSession.activity_id == member.activity_id, ClassSession.branch_id == member.branch_id,
        ClassSession.day.between(monday, sunday), ClassSession.status != ClassStatus.CANCELLED))
    declared = health.latest_dates(db, [member.id]).get(member.id)
    return PortalPlan(member_name=f'{member.first_name} {member.last_name}',
                      activity=ActivityOut.model_validate(member.activity),
                      branch=BranchOut.model_validate(member.branch),
                      joined_on=member.joined_on, paid_until=max(account.paid, default=None),
                      next_due=account.fees.next_due,
                      medical_certificate_until=member.medical_certificate_until,
                      health_declaration_until=health.valid_until(declared) if declared else None,
                      classes_per_week=per_week or 0)


@router.get('/classes', response_model=list[PortalClass])
def my_schedule(db: DB, user: MemberUser, week_of: date | None = None):
    """CU Consultar Cronograma de Clases: the classes of the member's activity in their branch,
    for one week, marking the ones the member is enrolled in."""
    member = _own_member(db, user)
    monday, sunday = _week(week_of or today())
    sessions = db.scalars(select(ClassSession)
                          .options(selectinload(ClassSession.enrollments), selectinload(ClassSession.teacher),
                                   selectinload(ClassSession.activity), selectinload(ClassSession.plan))
                          .where(ClassSession.activity_id == member.activity_id,
                                 ClassSession.branch_id == member.branch_id, ClassSession.day.between(monday, sunday))
                          .order_by(ClassSession.day, ClassSession.start_time))
    open_account = member.status == MemberStatus.ACTIVE and _account(db, member).allows_entry()
    moment = (today(), now().time())
    return [PortalClass(id=s.id, activity=s.activity.name, day=s.day, start_time=s.start_time, end_time=s.end_time,
                        room=s.room, teacher_name=s.teacher.full_name if s.teacher else None, capacity=s.capacity,
                        enrolled=len(s.enrollments), status=s.status, cancel_reason=s.cancel_reason,
                        i_am_enrolled=any(e.member_id == member.id for e in s.enrollments),
                        can_enroll=(open_account and s.status == ClassStatus.SCHEDULED
                                    and (s.day, s.start_time) > moment and len(s.enrollments) < s.capacity),
                        plan_name=s.plan.name if s.plan else None) for s in sessions]


def _own_class(db, class_id: int, member: Member) -> ClassSession:
    """A class of the schedule of the member that has not started."""
    session = load_class(db, class_id)
    if (session.activity_id, session.branch_id) != (member.activity_id, member.branch_id):
        raise not_found('la clase')
    if (session.day, session.start_time) <= (today(), now().time()):
        raise conflict('La clase ya empezó')
    return session


@router.post('/classes/{class_id}/enrollment', status_code=204)
def join_class(class_id: int, db: DB, user: MemberUser):
    """The member takes a place without going through the front desk, with the same rules and the same lock."""
    member = _own_member(db, user)
    _own_class(db, class_id, member)
    if member.status == MemberStatus.ACTIVE and not _account(db, member).allows_entry():
        raise conflict('Tenés una cuota vencida: pagala para anotarte')
    enroll_member(db, class_id, member, user)


@router.delete('/classes/{class_id}/enrollment', status_code=204)
def leave_class(class_id: int, db: DB, user: MemberUser):
    member = _own_member(db, user)
    unenroll_member(db, _own_class(db, class_id, member), member.id, user)


@router.get('/attendance', response_model=PortalAttendance)
def my_attendance(db: DB, user: MemberUser, days: Annotated[int, Query(ge=7, le=365)] = 90):
    """CU Consultar Historial de Asistencia: entries to the gym and the classes attended or missed."""
    member = _own_member(db, user)
    since = today() - timedelta(days=days)
    visits = list(db.scalars(select(CheckIn).options(selectinload(CheckIn.branch))
                             .where(CheckIn.member_id == member.id, CheckIn.at >= since)
                             .order_by(CheckIn.at.desc())))
    class_ids = [v.class_session_id for v in visits if v.class_session_id]
    sessions = {s.id: s for s in db.scalars(select(ClassSession).options(selectinload(ClassSession.activity))
                                            .where(ClassSession.id.in_(class_ids)))} if class_ids else {}
    enrollments = db.scalars(select(Enrollment).join(ClassSession)
                             .options(selectinload(Enrollment.session).selectinload(ClassSession.activity))
                             .where(Enrollment.member_id == member.id, ClassSession.day.between(since, today()),
                                    ClassSession.status != ClassStatus.CANCELLED)
                             .order_by(ClassSession.day.desc(), ClassSession.start_time.desc()))
    classes = [PortalClassAttendance(day=e.session.day, start_time=e.session.start_time,
                                     activity=e.session.activity.name, attended=e.attended) for e in enrollments]
    first_of_month = month_start(today())
    return PortalAttendance(
        visits=[PortalVisit(at=v.at, branch=v.branch.name, allowed=v.allowed, reasons=v.reasons,
                            class_name=sessions[v.class_session_id].activity.name
                            if v.class_session_id in sessions else None) for v in visits],
        classes=classes,
        visits_this_month=sum(1 for v in visits if v.allowed and health.local_day(v.at) >= first_of_month),
        classes_attended=sum(1 for c in classes if c.attended),
        classes_missed=sum(1 for c in classes if c.attended is False))


@router.get('/health-declaration', response_model=HealthForm)
def my_health_declaration(db: DB, user: MemberUser):
    """CU Completar Declaración Jurada de Salud: the questions and the current declaration."""
    member = _own_member(db, user)
    current = health.latest(db, member.id)
    return HealthForm(questions=[HealthQuestion(key=k, text=t) for k, t in health.QUESTIONS.items()],
                      current=health.declaration_out(current, today()) if current else None)


@router.post('/health-declaration', response_model=HealthDeclarationOut, status_code=201)
def submit_health_declaration(body: HealthDeclarationIn, db: DB, user: MemberUser):
    member = _own_member(db, user)
    errors = {}
    if set(body.answers) != set(health.QUESTIONS):
        errors['answers'] = 'Respondé todas las preguntas'
    if any(body.answers.values()) and not body.details:
        errors['details'] = 'Contanos el detalle de lo que marcaste con «Sí»'
    if not body.accepted:
        errors['accepted'] = 'Tenés que aceptar la declaración'
    if errors:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            {'message': 'Revisá la declaración', 'fields': errors})
    declaration = HealthDeclaration(member_id=member.id, answers=body.answers, details=body.details or None,
                                    emergency_contact=body.emergency_contact, emergency_phone=body.emergency_phone,
                                    signature=body.signature, user_id=user.id, submitted_at=now())
    db.add(declaration)
    db.flush()
    audit.record(db, user, 'create', 'health_declaration', declaration.id,
                 {'member_id': member.id, 'answered_yes': sum(body.answers.values())})
    db.commit()
    return health.declaration_out(declaration, today())
