"""Entry control and attendance (RU2, RU15)."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, get_or_404, require
from ..models import Branch, CheckIn, ClassSession, ClassStatus, Enrollment, Member, User
from ..schemas import CheckInCreate, CheckInOut, Page
from ..services import health
from ..services.access import check_access
from ..services.account import Account
from ..services.fees import paid_periods

router = APIRouter(tags=['asistencia'])
Reader = Annotated[User, Depends(require('checkins.read'))]


def checkin_out(c: CheckIn, warnings: list[str] | None = None) -> CheckInOut:
    m = c.member
    return CheckInOut(id=c.id, at=c.at, member_id=m.id, member_name=f'{m.first_name} {m.last_name}', dni=m.dni,
                      activity=m.activity.name, branch=c.branch.name, allowed=c.allowed, reasons=c.reasons,
                      warnings=warnings or [], registered_by=c.registered_by.full_name,
                      class_session_id=c.class_session_id)


@router.post('/checkins', response_model=CheckInOut, status_code=201)
def register_checkin(body: CheckInCreate, db: DB, user: Annotated[User, Depends(require('checkins.write'))]):
    """RSW 2.1.1–2.1.3: validates fee and medical certificate; a blocked attempt is recorded too."""
    if body.member_id:
        member = get_or_404(db, Member, body.member_id, 'el socio')
    elif body.dni:
        member = db.scalar(select(Member).where(Member.dni == body.dni))
        if member is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f'No hay ningún socio con DNI {body.dni}')
    else:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Indicá el DNI o el socio')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    day = today()
    account = Account(member, paid_periods(db, [member.id])[member.id], day)
    access = check_access(member, account, day, health.latest_dates(db, [member.id]).get(member.id))

    blocks = list(access.blocks)
    session = None
    if body.class_session_id:
        session = get_or_404(db, ClassSession, body.class_session_id, 'la clase')
        if session.status != ClassStatus.SCHEDULED or session.day != day or session.branch_id != body.branch_id:
            blocks.append('La clase no se dicta hoy en esta sucursal')
    checkin = CheckIn(member_id=member.id, branch_id=body.branch_id, class_session_id=body.class_session_id,
                      at=now(), allowed=not blocks, reasons=blocks, registered_by_id=user.id)
    db.add(checkin)
    if session and checkin.allowed:
        enrollment = db.scalar(select(Enrollment).where(Enrollment.session_id == session.id,
                                                        Enrollment.member_id == member.id))
        if enrollment:
            enrollment.attended = True
    db.flush()
    audit.record(db, user, 'checkin' if checkin.allowed else 'checkin_blocked', 'member', member.id,
                 {'branch_id': body.branch_id, 'reasons': blocks})
    db.commit()
    db.refresh(checkin)
    return checkin_out(checkin, access.warnings)


@router.get('/checkins', response_model=Page[CheckInOut])
def list_checkins(db: DB, _: Reader, member_id: int | None = None, branch_id: int | None = None,
                  activity_id: int | None = None, since: date | None = None, until: date | None = None,
                  allowed: bool | None = None, limit: Annotated[int, Query(le=500)] = 100, offset: int = 0):
    """RSW 2.1.4: history filtered by dates, activity or branch."""
    query = select(CheckIn).join(Member).options(
        selectinload(CheckIn.member).selectinload(Member.activity), selectinload(CheckIn.branch),
        selectinload(CheckIn.registered_by))
    if member_id:
        query = query.where(CheckIn.member_id == member_id)
    if branch_id:
        query = query.where(CheckIn.branch_id == branch_id)
    if activity_id:
        query = query.where(Member.activity_id == activity_id)
    if since:
        query = query.where(func.date(CheckIn.at) >= since)
    if until:
        query = query.where(func.date(CheckIn.at) <= until)
    if allowed is not None:
        query = query.where(CheckIn.allowed.is_(allowed))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(CheckIn.at.desc()).limit(limit).offset(offset))
    return Page[CheckInOut](total=total, items=[checkin_out(c) for c in rows])
