"""Notifications (RU11): event notices and automatic alerts, deduplicated per day.

`sync_alerts` looks at the current state (fees, certificates, stock, machines, attendance)
and creates the alerts that do not exist yet for today. It runs at startup and whenever
someone opens the notifications.
"""
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import today as today_
from ..models import (Branch, CheckIn, Incident, Machine, Member, MemberStatus, Message, Notification, Product,
                      Role, Stock, User)
from .fees import fee_status, paid_periods
from .formatting import fdate, fperiod
from .health import entry_warning, latest_dates

FRONT_DESK = [Role.MANAGER.value, Role.BRANCH_MANAGER.value, Role.SECRETARY.value]
MANAGERS = [Role.MANAGER.value, Role.BRANCH_MANAGER.value]
MACHINES = [Role.MANAGER.value, Role.BRANCH_MANAGER.value, Role.MAINTENANCE.value]


def notify(db: Session, kind: str, title: str, *, body: str | None = None, link: str | None = None,
           roles: list[str] | None = None, user_id: int | None = None, branch_id: int | None = None,
           dedupe_key: str | None = None) -> Notification | None:
    """Creates a notification (and its simulated e-mail for users who asked for it).

    With a dedupe_key, a notification that already exists is not repeated.
    """
    if dedupe_key and db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    note = Notification(kind=kind, title=title, body=body, link=link, roles=roles or [], user_id=user_id,
                        branch_id=branch_id, dedupe_key=dedupe_key)
    db.add(note)
    _email_copies(db, note)
    return note


def _recipients(db: Session, note: Notification) -> list[User]:
    query = select(User).where(User.is_active.is_(True))
    if note.user_id:
        query = query.where(User.id == note.user_id)
    else:
        query = query.where(User.role.in_([Role(r) for r in note.roles]))
        if note.branch_id:
            query = query.where(or_(User.branch_id == note.branch_id, User.role == Role.MANAGER))
    return list(db.scalars(query))


def _email_copies(db: Session, note: Notification) -> None:
    """RSW 11.1.2: optional e-mail copy. E-mail delivery is simulated: it goes to the outbox."""
    wanted = [u for u in _recipients(db, note) if (u.preferences or {}).get('email')]
    if wanted:
        note.emailed = True
        db.add(Message(channel='email', audience='staff:notification', subject=note.title, body=note.body or '',
                       recipients=[{'name': u.full_name, 'contact': u.username} for u in wanted]))


def for_user(db: Session, user: User, limit: int = 50) -> list[Notification]:
    """Notifications addressed to the user, or to their role (in their branch, or all if manager)."""
    candidates = db.scalars(select(Notification).order_by(Notification.created_at.desc()).limit(500))
    result = []
    for note in candidates:
        if note.user_id is not None:
            if note.user_id == user.id:
                result.append(note)
        elif user.role.value in note.roles and (
                note.branch_id is None or user.role == Role.MANAGER or note.branch_id == user.branch_id):
            result.append(note)
        if len(result) >= limit:
            break
    return result


def sync_alerts(db: Session, today: date | None = None) -> int:
    """Creates today's automatic alerts (RSW 3.1.3, 6.1.5, 7.1.3, 11.1.1). Returns how many were new."""
    today = today or today_()
    settings = get_settings()
    stamp = today.isoformat()
    created = 0

    def add(**kwargs) -> None:
        nonlocal created
        if notify(db, **kwargs):
            created += 1

    branches = {b.id: b.name for b in db.scalars(select(Branch))}

    # Fees and medical certificates, grouped by branch.
    members = list(db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE)))
    paid = paid_periods(db, [m.id for m in members]) if members else {}
    overdue, due_soon, cert_expired, cert_soon = Counter(), Counter(), Counter(), Counter()
    for m in members:
        fs = fee_status(m, paid[m.id], today)
        if fs.overdue:
            overdue[m.branch_id] += 1
        elif fs.due_soon:
            due_soon[m.branch_id] += 1
        cert = m.medical_certificate_until
        if cert is None or cert < today:
            cert_expired[m.branch_id] += 1
        elif (cert - today).days <= settings.warning_days:
            cert_soon[m.branch_id] += 1
    for bid, n in overdue.items():
        add(kind='fee_overdue', title=f'{n} socio(s) con la cuota vencida en {branches[bid]}',
            link='/socios?estado=morosos', roles=FRONT_DESK, branch_id=bid, dedupe_key=f'fee_overdue:{bid}:{stamp}')
    for bid, n in due_soon.items():
        add(kind='fee_due',
            title=f'{n} cuota(s) vencen en los próximos {settings.warning_days} días en {branches[bid]}',
            link='/socios?estado=por_vencer', roles=FRONT_DESK, branch_id=bid, dedupe_key=f'fee_due:{bid}:{stamp}')
    for bid, n in cert_expired.items():
        add(kind='certificate', title=f'{n} socio(s) sin certificado médico vigente en {branches[bid]}',
            link='/socios?estado=sin_certificado', roles=FRONT_DESK, branch_id=bid,
            dedupe_key=f'cert_expired:{bid}:{stamp}')
    for bid, n in cert_soon.items():
        add(kind='certificate', title=f'{n} certificado(s) médico(s) vencen pronto en {branches[bid]}',
            link='/socios?estado=sin_certificado', roles=FRONT_DESK, branch_id=bid,
            dedupe_key=f'cert_soon:{bid}:{stamp}')

    # Notices for members with a portal account (2026 design, CU "Consultar Notificaciones"):
    # each one is created once per period or due date, not every day.
    portal_users = dict(db.execute(select(User.member_id, User.id).where(
        User.member_id.is_not(None), User.is_active.is_(True))).all())
    declared = latest_dates(db, list(portal_users))
    for m in members:
        uid = portal_users.get(m.id)
        if uid is None:
            continue
        fs = fee_status(m, paid[m.id], today)
        if fs.overdue:
            months = ', '.join(fperiod(p) for p in fs.overdue)
            add(kind='fee_overdue', title=f'Tenés la cuota vencida: {months}', link='/pagar', user_id=uid,
                body='Podés pagarla desde «Realizar pago».', dedupe_key=f'member_overdue:{m.id}:{fs.overdue[0]}')
        elif fs.due_soon and fs.next_due:
            add(kind='fee_due', title=f'Tu cuota vence el {fdate(fs.next_due)}', link='/', user_id=uid,
                dedupe_key=f'member_due:{m.id}:{fs.next_due}')
        warning = entry_warning(declared.get(m.id), today)
        if warning:
            add(kind='health_declaration', title=warning, body='Completala desde «Declaración de salud».',
                link='/salud', user_id=uid, dedupe_key=f'member_health:{m.id}:{today:%Y-%m}')

    # RSW 11.1.1 "inasistencias": active members who have not come in for 30 days.
    last_visit = dict(db.execute(select(CheckIn.member_id, func.max(CheckIn.at))
                                 .where(CheckIn.allowed.is_(True)).group_by(CheckIn.member_id)).all())
    absent = Counter(m.branch_id for m in members
                     if m.joined_on < today - timedelta(days=30)
                     and (m.id not in last_visit or last_visit[m.id].date() < today - timedelta(days=30)))
    for bid, n in absent.items():
        add(kind='absence', title=f'{n} socio(s) no vienen hace más de 30 días a {branches[bid]}',
            link='/informes?tipo=asistencia', roles=MANAGERS, branch_id=bid, dedupe_key=f'absence:{bid}:{stamp}')

    # Stock: low quantity and products about to expire.
    for stock in db.scalars(select(Stock).join(Product)):
        product = stock.product
        if stock.quantity <= product.min_stock:
            add(kind='low_stock',
                title=f'Stock bajo: {product.name} ({stock.quantity} u.) en {branches[stock.branch_id]}',
                link='/stock', roles=FRONT_DESK, branch_id=stock.branch_id,
                dedupe_key=f'low_stock:{product.id}:{stock.branch_id}:{stamp}')
        if stock.expires_on and stock.quantity > 0 and stock.expires_on <= today + timedelta(days=30):
            add(kind='expiring_product',
                title=f'{product.name} vence el {fdate(stock.expires_on)} en {branches[stock.branch_id]}',
                link='/stock', roles=FRONT_DESK, branch_id=stock.branch_id,
                dedupe_key=f'expiring:{product.id}:{stock.branch_id}:{stamp}')

    # Machines: warranty, service and recurring incidents.
    recent = Counter(db.scalars(select(Incident.machine_id).where(
        Incident.reported_at >= today - timedelta(days=90))))
    for machine in db.scalars(select(Machine)):
        where = branches[machine.branch_id]
        if machine.warranty_until and today <= machine.warranty_until <= today + timedelta(days=30):
            add(kind='warranty', title=f'La garantía de {machine.code} ({machine.kind}) vence el '
                                       f'{fdate(machine.warranty_until)}',
                link=f'/maquinas/{machine.id}', roles=MACHINES, branch_id=machine.branch_id,
                dedupe_key=f'warranty:{machine.id}:{stamp}')
        if machine.next_service_on and machine.next_service_on <= today + timedelta(days=settings.warning_days):
            late = machine.next_service_on < today
            add(kind='service', title=f'{"Service atrasado" if late else "Service próximo"}: {machine.code} '
                                      f'({machine.kind}) en {where}, {fdate(machine.next_service_on)}',
                link=f'/maquinas/{machine.id}', roles=MACHINES, branch_id=machine.branch_id,
                dedupe_key=f'service:{machine.id}:{stamp}')
        if recent[machine.id] >= 3:
            add(kind='recurring_incidents',
                title=f'{machine.code} ({machine.kind}) tuvo {recent[machine.id]} incidencias en 90 días',
                link=f'/maquinas/{machine.id}', roles=MACHINES, branch_id=machine.branch_id,
                dedupe_key=f'recurring:{machine.id}:{stamp}')
    try:
        db.commit()
    except IntegrityError:  # another request created the same alerts at the same time
        db.rollback()
        return 0
    return created
