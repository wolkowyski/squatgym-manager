"""Notifications (RU11): event notices and automatic alerts, deduplicated per day.

`sync_alerts` looks at the current state (fees, certificates, stock, machines, attendance)
and creates the alerts that do not exist yet for today. It runs at startup and whenever
someone opens the notifications, so it reads everything it needs in a fixed number of queries.
"""
from collections import Counter
from collections.abc import Iterator
from datetime import date, timedelta
from itertools import chain

from sqlalchemy import and_, cast, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import today as today_
from ..models import Branch, CheckIn, Incident, Machine, Member, MemberStatus, Message, Notification, Role, Stock, User
from .fees import FeeStatus, fee_status, paid_periods
from .formatting import fdate, fperiod
from .health import entry_warning, latest_dates

FRONT_DESK = [Role.MANAGER.value, Role.BRANCH_MANAGER.value, Role.SECRETARY.value]
MANAGERS = [Role.MANAGER.value, Role.BRANCH_MANAGER.value]
MACHINES = [Role.MANAGER.value, Role.BRANCH_MANAGER.value, Role.MAINTENANCE.value]


def notify(db: Session, kind: str, title: str, *, body: str | None = None, link: str | None = None,
           roles: list[str] | None = None, user_id: int | None = None, branch_id: int | None = None,
           dedupe_key: str | None = None, readers: list[User] | None = None) -> None:
    """Creates a notification, and its simulated e-mail for the users who asked for it. `readers` are those users,
    for whoever creates many notifications and already has them."""
    note = Notification(kind=kind, title=title, body=body, link=link, roles=roles or [], user_id=user_id,
                        branch_id=branch_id, dedupe_key=dedupe_key)
    db.add(note)
    # RSW 11.1.2: optional e-mail copy. E-mail delivery is simulated: it goes to the outbox.
    wanted = [u for u in (email_readers(db) if readers is None else readers) if _is_for(note, u)]
    if wanted:
        note.emailed = True
        db.add(Message(channel='email', audience='staff:notification', subject=title, body=body or '',
                       recipients=[{'name': u.full_name, 'contact': u.username} for u in wanted]))


def email_readers(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.is_active.is_(True), User.preferences['email'].as_boolean())))


def _is_for(note: Notification, user: User) -> bool:
    if note.user_id is not None:
        return note.user_id == user.id
    return user.role.value in note.roles and (
        note.branch_id is None or user.role == Role.MANAGER or note.branch_id == user.branch_id)


def for_user(db: Session, user: User, limit: int = 50) -> list[Notification]:
    """Notifications addressed to the user, or to their role (in their branch, or all if manager): the same rule as
    `_is_for`, in SQL."""
    branch = True if user.role == Role.MANAGER else or_(Notification.branch_id.is_(None),
                                                        Notification.branch_id == user.branch_id)
    role = cast(Notification.roles, JSONB).contains([user.role.value])
    mine = or_(Notification.user_id == user.id, and_(Notification.user_id.is_(None), role, branch))
    return list(db.scalars(select(Notification).where(mine)
                           .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)))


# ---- automatic alerts: each function yields the arguments of notify() --------------------------
def _front_desk(members: list[Member], fees: dict[int, FeeStatus], branches: dict[int, str],
                today: date) -> Iterator[dict]:
    """Fees and medical certificates, one notice per branch and topic (RSW 3.1.3)."""
    soon = get_settings().warning_days
    count: dict[str, Counter] = {'fee_overdue': Counter(), 'fee_due': Counter(), 'cert_expired': Counter(),
                                 'cert_soon': Counter()}
    for m in members:
        if fees[m.id].overdue:
            count['fee_overdue'][m.branch_id] += 1
        elif fees[m.id].due_soon:
            count['fee_due'][m.branch_id] += 1
        until = m.medical_certificate_until
        if until is None or until < today:
            count['cert_expired'][m.branch_id] += 1
        elif (until - today).days <= soon:
            count['cert_soon'][m.branch_id] += 1
    texts = {'fee_overdue': ('fee_overdue', '{} socio(s) con la cuota vencida en {}', 'morosos'),
             'fee_due': ('fee_due', f'{{}} cuota(s) vencen en los próximos {soon} días en {{}}', 'por_vencer'),
             'cert_expired': ('certificate', '{} socio(s) sin certificado médico vigente en {}', 'sin_certificado'),
             'cert_soon': ('certificate', '{} certificado(s) médico(s) vencen pronto en {}', 'sin_certificado')}
    for topic, (kind, title, estado) in texts.items():
        for branch_id, n in count[topic].items():
            yield dict(kind=kind, title=title.format(n, branches[branch_id]), link=f'/socios?estado={estado}',
                       roles=FRONT_DESK, branch_id=branch_id, dedupe_key=f'{topic}:{branch_id}:{today}')


def _portal(db: Session, members: list[Member], fees: dict[int, FeeStatus], today: date) -> Iterator[dict]:
    """Notices for members with a portal account (2026 design, CU "Consultar Notificaciones"): each one is created
    once per period or due date, not every day."""
    users = dict(db.execute(select(User.member_id, User.id).where(
        User.member_id.is_not(None), User.is_active.is_(True))).all())
    declared = latest_dates(db, list(users))
    for m in members:
        if m.id not in users:
            continue
        user_id, fs = users[m.id], fees[m.id]
        if fs.overdue:
            yield dict(kind='fee_overdue', title=f'Tenés la cuota vencida: {", ".join(fperiod(p) for p in fs.overdue)}',
                       body='Podés pagarla desde «Realizar pago».', link='/pagar', user_id=user_id,
                       dedupe_key=f'member_overdue:{m.id}:{fs.overdue[0]}')
        elif fs.due_soon and fs.next_due:
            yield dict(kind='fee_due', title=f'Tu cuota vence el {fdate(fs.next_due)}', link='/', user_id=user_id,
                       dedupe_key=f'member_due:{m.id}:{fs.next_due}')
        warning = entry_warning(declared.get(m.id), today)
        if warning:
            yield dict(kind='health_declaration', title=warning, body='Completala desde «Declaración de salud».',
                       link='/salud', user_id=user_id, dedupe_key=f'member_health:{m.id}:{today:%Y-%m}')


def _absences(db: Session, members: list[Member], branches: dict[int, str], today: date) -> Iterator[dict]:
    """RSW 11.1.1 "inasistencias": active members who have not come in for 30 days."""
    limit = today - timedelta(days=30)
    came = set(db.scalars(select(CheckIn.member_id).where(CheckIn.allowed.is_(True), func.date(CheckIn.at) >= limit)
                          .distinct()))
    absent = Counter(m.branch_id for m in members if m.joined_on < limit and m.id not in came)
    for branch_id, n in absent.items():
        yield dict(kind='absence', title=f'{n} socio(s) no vienen hace más de 30 días a {branches[branch_id]}',
                   link='/informes?tipo=asistencia', roles=MANAGERS, branch_id=branch_id,
                   dedupe_key=f'absence:{branch_id}:{today}')


def _stock(db: Session, branches: dict[int, str], today: date) -> Iterator[dict]:
    """Low quantity and products about to expire (RSW 6.1.5)."""
    for stock in db.scalars(select(Stock).options(selectinload(Stock.product))):
        product, where = stock.product, branches[stock.branch_id]
        common = dict(link='/stock', roles=FRONT_DESK, branch_id=stock.branch_id)
        if stock.quantity <= product.min_stock:
            yield dict(kind='low_stock', title=f'Stock bajo: {product.name} ({stock.quantity} u.) en {where}',
                       dedupe_key=f'low_stock:{product.id}:{stock.branch_id}:{today}', **common)
        if stock.expires_on and stock.quantity > 0 and stock.expires_on <= today + timedelta(days=30):
            yield dict(kind='expiring_product', title=f'{product.name} vence el {fdate(stock.expires_on)} en {where}',
                       dedupe_key=f'expiring:{product.id}:{stock.branch_id}:{today}', **common)


def _machines(db: Session, branches: dict[int, str], today: date) -> Iterator[dict]:
    """Warranty, service and recurring incidents (RSW 7.1.3)."""
    recent = Counter(db.scalars(select(Incident.machine_id).where(Incident.reported_at >= today - timedelta(days=90))))
    for machine in db.scalars(select(Machine)):
        name = f'{machine.code} ({machine.kind})'
        common = dict(link=f'/maquinas/{machine.id}', roles=MACHINES, branch_id=machine.branch_id)
        if machine.warranty_until and today <= machine.warranty_until <= today + timedelta(days=30):
            yield dict(kind='warranty', title=f'La garantía de {name} vence el {fdate(machine.warranty_until)}',
                       dedupe_key=f'warranty:{machine.id}:{today}', **common)
        service = machine.next_service_on
        if service and service <= today + timedelta(days=get_settings().warning_days):
            when = 'Service atrasado' if service < today else 'Service próximo'
            yield dict(kind='service', title=f'{when}: {name} en {branches[machine.branch_id]}, {fdate(service)}',
                       dedupe_key=f'service:{machine.id}:{today}', **common)
        if recent[machine.id] >= 3:
            yield dict(kind='recurring_incidents', title=f'{name} tuvo {recent[machine.id]} incidencias en 90 días',
                       dedupe_key=f'recurring:{machine.id}:{today}', **common)


def sync_alerts(db: Session, today: date | None = None) -> int:
    """Creates today's automatic alerts. Returns how many were new."""
    today = today or today_()
    branches = {b.id: b.name for b in db.scalars(select(Branch))}
    members = list(db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE)
                              .options(selectinload(Member.status_history), selectinload(Member.activity))))
    paid = paid_periods(db, [m.id for m in members])
    fees = {m.id: fee_status(m, paid[m.id], today) for m in members}
    alerts = {a['dedupe_key']: a for a in chain(
        _front_desk(members, fees, branches, today), _portal(db, members, fees, today),
        _absences(db, members, branches, today), _stock(db, branches, today), _machines(db, branches, today))}
    known = set(db.scalars(select(Notification.dedupe_key).where(Notification.dedupe_key.in_(alerts))))
    new = [alert for key, alert in alerts.items() if key not in known]
    if not new:
        return 0
    readers = email_readers(db)
    for alert in new:
        notify(db, readers=readers, **alert)
    try:
        db.commit()
    except IntegrityError:  # another request created the same alerts at the same time
        db.rollback()
        return 0
    return len(new)
