"""Notifications (RU11) and messages to members and staff (RU9).

WhatsApp and e-mail are not connected to a real provider: messages are stored in an
outbox with status "simulated", with the list of recipients they would go to.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import today
from ..deps import DB, CurrentUser, get_or_404, not_found, require
from ..models import Employee, Member, MemberStatus, Message, Notification, Role, User
from ..schemas import MessageIn, MessageOut, NotificationOut
from ..services.fees import fee_status, paid_periods
from ..services.notifications import for_user, notify, sync_alerts

router = APIRouter(tags=['comunicación'])


def notification_out(n: Notification, user: User) -> NotificationOut:
    return NotificationOut(id=n.id, created_at=n.created_at, kind=n.kind, title=n.title, body=n.body, link=n.link,
                           read=user.id in n.read_by)


@router.get('/notifications', response_model=list[NotificationOut])
def my_notifications(db: DB, user: CurrentUser, unread_only: bool = False,
                     limit: Annotated[int, Query(le=200)] = 50):
    if (user.preferences or {}).get('in_app', True) is False:
        return []
    sync_alerts(db)
    notes = [notification_out(n, user) for n in for_user(db, user, limit=500 if unread_only else limit)]
    if unread_only:
        notes = [n for n in notes if not n.read]
    return notes[:limit]


@router.post('/notifications/{notification_id}/read', status_code=204)
def mark_read(notification_id: int, db: DB, user: CurrentUser):
    # Locked: two people of the same role may open it at once, and each one adds their id to the same list.
    note = db.scalar(select(Notification).where(Notification.id == notification_id).with_for_update())
    if note is None:
        raise not_found('la notificación')
    if user.id not in note.read_by:
        note.read_by = [*note.read_by, user.id]
    db.commit()


@router.post('/notifications/read-all', status_code=204)
def mark_all_read(db: DB, user: CurrentUser):
    for note in for_user(db, user, limit=500):
        if user.id not in note.read_by:
            note.read_by = [*note.read_by, user.id]
    db.commit()


def _contact(channel: str, phone: str | None, email: str | None) -> str:
    return (phone if channel == 'whatsapp' else email) or phone or email or '-'


@router.post('/messages', response_model=MessageOut, status_code=201)
def send_message(body: MessageIn, db: DB, user: Annotated[User, Depends(require('messages.send'))]):
    """RSW 9.1.1 / 9.1.2: message to a group (members of a branch, debtors, teachers...) or to one member."""
    recipients: list[dict] = []
    accounts = select(User).where(User.is_active.is_(True))  # who reads it inside the system
    if body.audience.startswith('members'):
        query = select(Member).where(Member.status == MemberStatus.ACTIVE)
        if body.audience == 'members:branch':
            if not body.branch_id:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Elegí la sucursal')
            query = query.where(Member.branch_id == body.branch_id)
        members = list(db.scalars(query.options(selectinload(Member.status_history), selectinload(Member.activity))))
        if body.audience == 'members:overdue':
            paid = paid_periods(db, [m.id for m in members])
            members = [m for m in members if fee_status(m, paid[m.id], today()).overdue]
        recipients = [{'name': f'{m.first_name} {m.last_name}', 'contact': _contact(body.channel, m.phone, m.email)}
                      for m in members]
        accounts = accounts.where(User.member_id.in_([m.id for m in members]))
    elif body.audience == 'member':
        member = get_or_404(db, Member, body.member_id or 0, 'el socio')
        recipients = [{'name': f'{member.first_name} {member.last_name}',
                       'contact': _contact(body.channel, member.phone, member.email)}]
        accounts = accounts.where(User.member_id == member.id)
    else:
        query = select(Employee).where(Employee.is_active.is_(True))
        if body.audience in ('staff:teacher', 'staff:advisor'):
            query = query.where(Employee.job == Role(body.audience.split(':')[1]))
        if body.branch_id:
            query = query.where(Employee.branch_id == body.branch_id)
        employees = list(db.scalars(query))
        recipients = [{'name': e.full_name, 'contact': _contact(body.channel, e.phone, e.email)} for e in employees]
        accounts = accounts.where(User.employee_id.in_([e.id for e in employees]))
    if body.channel == 'system':  # it reaches whoever has a user, as one more notice
        readers = list(db.scalars(accounts))
        recipients = [{'name': u.full_name, 'contact': u.username} for u in readers]
        for u in readers:
            notify(db, 'message', body.subject, body=body.body, user_id=u.id)
    if not recipients:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Nadie de ese grupo tiene usuario en el sistema: '
                            'mandalo por WhatsApp o correo' if body.channel == 'system'
                            else 'No hay destinatarios para ese grupo')
    audience = body.audience + (f':{body.branch_id}' if body.branch_id else '') + (
        f':{body.member_id}' if body.member_id else '')
    message = Message(channel=body.channel, audience=audience, subject=body.subject, body=body.body,
                      recipients=recipients, sent_by_id=user.id,
                      status='delivered' if body.channel == 'system' else 'simulated')
    db.add(message)
    db.flush()
    audit.record(db, user, 'send', 'message', message.id, {'channel': body.channel, 'audience': audience,
                                                           'recipients': len(recipients)})
    db.commit()
    db.refresh(message)
    return message_out(message)


def message_out(m: Message) -> MessageOut:
    return MessageOut(id=m.id, created_at=m.created_at, channel=m.channel, audience=m.audience, subject=m.subject,
                      body=m.body, recipients=m.recipients, sent_by=m.sent_by.full_name if m.sent_by else 'Sistema',
                      status=m.status)


@router.get('/messages', response_model=list[MessageOut])
def list_messages(db: DB, _: Annotated[User, Depends(require('messages.send'))], channel: str | None = None,
                  limit: Annotated[int, Query(le=500)] = 100):
    """RSW 9.1.3: record of every message sent."""
    query = select(Message)
    if channel:
        query = query.where(Message.channel == channel)
    return [message_out(m) for m in db.scalars(query.order_by(Message.created_at.desc()).limit(limit))]
