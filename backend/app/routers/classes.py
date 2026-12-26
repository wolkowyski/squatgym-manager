"""Classes and activities (RU4, RU14): schedule, quotas, enrolment, attendance, cancellation."""
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, CurrentUser, conflict, get_or_404, not_found, require
from ..models import (Activity, Branch, ClassSession, ClassStatus, Employee, Enrollment, Member, MemberStatus, Message,
                      Role, User)
from ..schemas import (ActivityOut, AttendanceMark, BranchOut, ClassCancel, ClassCreate, ClassDetail, ClassOut,
                       ClassUpdate, EnrollmentOut)
from ..services.formatting import fdate
from ..services.notifications import notify

router = APIRouter(tags=['clases'])
Reader = Annotated[User, Depends(require('classes.read'))]
Writer = Annotated[User, Depends(require('classes.write'))]
FIELDS = ['teacher_id', 'room', 'day', 'start_time', 'end_time', 'capacity']


def _query():
    return select(ClassSession).options(selectinload(ClassSession.activity), selectinload(ClassSession.branch),
                                        selectinload(ClassSession.teacher), selectinload(ClassSession.plan),
                                        selectinload(ClassSession.enrollments))


def class_out(s: ClassSession) -> ClassOut:
    return ClassOut(id=s.id, activity=ActivityOut.model_validate(s.activity), branch=BranchOut.model_validate(s.branch),
                    teacher_id=s.teacher_id, teacher_name=s.teacher.full_name if s.teacher else None, room=s.room,
                    day=s.day, start_time=s.start_time, end_time=s.end_time, capacity=s.capacity,
                    enrolled=len(s.enrollments), status=s.status, cancel_reason=s.cancel_reason,
                    plan_id=s.plan_id, plan_name=s.plan.name if s.plan else None)


def class_detail(s: ClassSession) -> ClassDetail:
    return ClassDetail(**class_out(s).model_dump(), enrollments=[
        EnrollmentOut(id=e.id, member_id=e.member_id, member_name=f'{e.member.first_name} {e.member.last_name}',
                      dni=e.member.dni, attended=e.attended)
        for e in sorted(s.enrollments, key=lambda e: (e.member.last_name, e.member.first_name))])


def load_class(db: Session, class_id: int, lock: bool = False) -> ClassSession:
    query = (_query().options(selectinload(ClassSession.enrollments).selectinload(Enrollment.member))
             .where(ClassSession.id == class_id).execution_options(populate_existing=True))
    if lock:
        query = query.with_for_update(of=ClassSession)
    session = db.scalar(query)
    if session is None:
        raise not_found('la clase')
    return session


def _check_slot(db: Session, s: ClassSession) -> None:
    """Same room or same teacher cannot have two classes at the same time. Whoever schedules on the same day waits
    here until this transaction ends, so two people cannot take the room at once."""
    db.execute(select(func.pg_advisory_xact_lock(s.day.toordinal())))
    if s.end_time <= s.start_time:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La clase debe terminar después de empezar')
    overlap = and_(ClassSession.day == s.day, ClassSession.status == ClassStatus.SCHEDULED,
                   ClassSession.start_time < s.end_time, ClassSession.end_time > s.start_time)
    if s.id:
        overlap = and_(overlap, ClassSession.id != s.id)
    if db.scalar(select(ClassSession.id).where(overlap, ClassSession.branch_id == s.branch_id,
                                               ClassSession.room == s.room)):
        raise conflict(f'El espacio "{s.room}" ya está ocupado el {fdate(s.day)} en ese horario')
    if s.teacher_id and db.scalar(select(ClassSession.id).where(overlap, ClassSession.teacher_id == s.teacher_id)):
        raise conflict(f'El profesor ya tiene otra clase el {fdate(s.day)} en ese horario')


def _teacher(db: Session, teacher_id: int | None) -> Employee | None:
    if teacher_id is None:
        return None
    teacher = get_or_404(db, Employee, teacher_id, 'el profesor')
    if teacher.job != Role.TEACHER or not teacher.is_active:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'El empleado elegido no es un profesor activo')
    return teacher


def _tell_members(db: Session, s: ClassSession, subject: str, body: str, user: User) -> None:
    """Notice to the enrolled members: WhatsApp (simulated in the outbox) and, for members
    with a portal account, a notification in the portal (2026 design)."""
    if s.enrollments:
        db.add(Message(channel='whatsapp', audience=f'class:{s.id}', subject=subject, body=body, sent_by_id=user.id,
                       recipients=[{'name': f'{e.member.first_name} {e.member.last_name}',
                                    'contact': e.member.phone or e.member.email or '-'} for e in s.enrollments]))
        portal_users = db.scalars(select(User.id).where(User.member_id.in_([e.member_id for e in s.enrollments]),
                                                        User.is_active.is_(True)))
        for uid in portal_users:
            notify(db, 'class_changed', subject, body=body, link='/cronograma', user_id=uid)


@router.get('/classes', response_model=list[ClassOut])
def schedule(db: DB, user: Reader, since: date | None = None, until: date | None = None,
             branch_id: int | None = None, teacher_id: int | None = None, activity_id: int | None = None,
             mine: bool = False, include_cancelled: bool = True):
    """RSW 4.1.2 / RSW 14.1.1: schedule by day, week or month; `mine` for the logged-in teacher."""
    since = since or today()
    until = until or since + timedelta(days=6)
    query = _query().where(ClassSession.day.between(since, until))
    if branch_id:
        query = query.where(ClassSession.branch_id == branch_id)
    if mine:
        teacher_id = user.employee_id or -1
    if teacher_id:
        query = query.where(ClassSession.teacher_id == teacher_id)
    if activity_id:
        query = query.where(ClassSession.activity_id == activity_id)
    if not include_cancelled:
        query = query.where(ClassSession.status != ClassStatus.CANCELLED)
    return [class_out(s) for s in db.scalars(query.order_by(ClassSession.day, ClassSession.start_time))]


@router.post('/classes', response_model=list[ClassOut], status_code=201)
def create_classes(body: ClassCreate, db: DB, user: Writer):
    """RSW 4.1.1: creates the class, optionally repeated weekly."""
    activity = get_or_404(db, Activity, body.activity_id, 'la actividad')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    _teacher(db, body.teacher_id)
    created = []
    for week in range(body.repeat_weeks):
        s = ClassSession(activity_id=activity.id, branch_id=body.branch_id, teacher_id=body.teacher_id,
                         room=body.room, day=body.day + timedelta(weeks=week), start_time=body.start_time,
                         end_time=body.end_time, capacity=body.capacity)
        _check_slot(db, s)
        db.add(s)
        db.flush()
        created.append(s.id)
        audit.record(db, user, 'create', 'class', s.id, audit.snapshot(s, FIELDS))
    db.commit()
    return [class_out(s) for s in db.scalars(_query().where(ClassSession.id.in_(created)).order_by(ClassSession.day))]


@router.get('/classes/{class_id}', response_model=ClassDetail)
def get_class(class_id: int, db: DB, _: Reader):
    return class_detail(load_class(db, class_id))


@router.patch('/classes/{class_id}', response_model=ClassDetail)
def update_class(class_id: int, body: ClassUpdate, db: DB, user: Writer):
    """RSW 4.1.4 / RSW 4.1.6: changes and teacher reassignment, notifying who is affected."""
    s = load_class(db, class_id, lock=True)
    if s.status != ClassStatus.SCHEDULED:
        raise conflict('Solo se pueden modificar clases programadas')
    changes = body.model_dump(exclude_unset=True)
    if 'capacity' in changes and changes['capacity'] < len(s.enrollments):
        raise conflict(f'Ya hay {len(s.enrollments)} inscriptos: el cupo no puede ser menor')
    old_teacher = s.teacher
    if 'teacher_id' in changes:
        _teacher(db, changes['teacher_id'])
    before = audit.snapshot(s, FIELDS)
    for key, value in changes.items():
        setattr(s, key, value)
    _check_slot(db, s)
    db.flush()
    db.refresh(s, ['teacher'])
    after = audit.snapshot(s, FIELDS)
    if before == after:
        return class_detail(s)
    audit.record(db, user, 'update', 'class', s.id, audit.diff(before, after))
    when = f'{s.activity.name} del {fdate(s.day)} a las {s.start_time:%H:%M}'
    if s.teacher_id != (old_teacher.id if old_teacher else None):
        for teacher in (old_teacher, s.teacher):
            if teacher and teacher.user:
                notify(db, 'class_reassigned', f'Cambio de profesor: {when}', link=f'/clases/{s.id}',
                       user_id=teacher.user.id,
                       body=f'Ahora la dicta {s.teacher.full_name if s.teacher else "un profesor a confirmar"}.')
        _tell_members(db, s, f'Cambio de profesor en {s.activity.name}',
                      f'La clase {when} la dicta {s.teacher.full_name if s.teacher else "un profesor a confirmar"}.',
                      user)
    if any(k in audit.diff(before, after) for k in ('day', 'start_time', 'end_time', 'room')):
        _tell_members(db, s, f'Cambio de horario en {s.activity.name}',
                      f'La clase ahora es el {fdate(s.day)} de {s.start_time:%H:%M} a {s.end_time:%H:%M} '
                      f'en {s.room}.', user)
    db.commit()
    return class_detail(load_class(db, s.id))


@router.post('/classes/{class_id}/cancel', response_model=ClassDetail)
def cancel_class(class_id: int, body: ClassCancel, db: DB, user: Writer):
    """RSW 4.1.4: cancels and notifies the teacher, the staff and the enrolled members."""
    s = load_class(db, class_id, lock=True)
    if s.status != ClassStatus.SCHEDULED:
        raise conflict('La clase no está programada')
    s.status, s.cancel_reason = ClassStatus.CANCELLED, body.reason
    when = f'{s.activity.name} del {fdate(s.day)} a las {s.start_time:%H:%M}'
    notify(db, 'class_cancelled', f'Clase cancelada: {when}', body=body.reason, link=f'/clases/{s.id}',
           roles=[Role.MANAGER.value, Role.BRANCH_MANAGER.value, Role.SECRETARY.value, Role.ADVISOR.value],
           branch_id=s.branch_id)
    if s.teacher and s.teacher.user:
        notify(db, 'class_cancelled', f'Se canceló tu clase: {when}', body=body.reason, user_id=s.teacher.user.id,
               link=f'/clases/{s.id}')
    _tell_members(db, s, f'Clase cancelada: {s.activity.name}', f'La clase {when} se canceló. Motivo: {body.reason}.',
                  user)
    audit.record(db, user, 'cancel', 'class', s.id, {'reason': body.reason})
    db.commit()
    return class_detail(load_class(db, s.id))


def enroll_member(db: Session, class_id: int, member: Member, user: User) -> None:
    """Enrols a member respecting the quota. The class row is locked so two concurrent
    enrolments cannot both take the last place."""
    s = load_class(db, class_id, lock=True)
    if s.status != ClassStatus.SCHEDULED or (s.day, s.end_time) <= (today(), now().time()):
        raise conflict('Solo se puede inscribir en clases programadas que no pasaron')
    if member.status != MemberStatus.ACTIVE:
        raise conflict('El socio está dado de baja')
    if any(e.member_id == member.id for e in s.enrollments):
        raise conflict('El socio ya está inscripto')
    if len(s.enrollments) >= s.capacity:
        raise conflict('No hay cupo disponible')
    s.enrollments.append(Enrollment(member_id=member.id))
    audit.record(db, user, 'enroll', 'class', s.id, {'member_id': member.id})
    db.commit()


def unenroll_member(db: Session, s: ClassSession, member_id: int, user: User) -> None:
    enrollment = next((e for e in s.enrollments if e.member_id == member_id), None)
    if enrollment is None:
        raise not_found('la inscripción')
    s.enrollments.remove(enrollment)
    audit.record(db, user, 'unenroll', 'class', s.id, {'member_id': member_id})
    db.commit()


Desk = Annotated[User, Depends(require('members.write'))]


@router.post('/classes/{class_id}/enrollments', response_model=ClassDetail, status_code=201)
def enroll(class_id: int, member_id: int, db: DB, user: Desk):
    enroll_member(db, class_id, get_or_404(db, Member, member_id, 'el socio'), user)
    return class_detail(load_class(db, class_id))


@router.delete('/classes/{class_id}/enrollments/{member_id}', response_model=ClassDetail)
def unenroll(class_id: int, member_id: int, db: DB, user: Desk):
    unenroll_member(db, load_class(db, class_id), member_id, user)
    return class_detail(load_class(db, class_id))


@router.put('/classes/{class_id}/attendance', response_model=ClassDetail)
def take_attendance(class_id: int, marks: list[AttendanceMark], db: DB, user: CurrentUser,
                    _: Annotated[User, Depends(require('classes.attendance'))]):
    """RSW 4.1.3 / RSW 14.1.2: a teacher marks attendance of their own classes."""
    s = load_class(db, class_id)
    if user.role == Role.TEACHER and s.teacher_id != user.employee_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Solo podés tomar asistencia en tus clases')
    if s.status == ClassStatus.CANCELLED or s.day > today():
        raise conflict('La asistencia se toma el día de la clase o después')
    by_member = {e.member_id: e for e in s.enrollments}
    for mark in marks:
        if mark.member_id not in by_member:
            raise conflict(f'El socio {mark.member_id} no está inscripto en esta clase')
        by_member[mark.member_id].attended = mark.attended
    if s.day < today() or all(e.attended is not None for e in s.enrollments):
        s.status = ClassStatus.DONE
    audit.record(db, user, 'attendance', 'class', s.id,
                 {'present': sum(1 for e in s.enrollments if e.attended), 'enrolled': len(s.enrollments)})
    db.commit()
    return class_detail(load_class(db, s.id))


@router.get('/teachers', response_model=list[dict])
def teachers(db: DB, _: Reader, class_id: int | None = None):
    """With a class, `busy` says who already teaches at that time (interview 2: "saber qué profesores están
    disponibles en cada horario y, si alguno falta, poder reasignarla")."""
    busy: set[int | None] = set()
    if class_id:
        s = load_class(db, class_id)
        busy = set(db.scalars(select(ClassSession.teacher_id).where(
            ClassSession.day == s.day, ClassSession.status == ClassStatus.SCHEDULED, ClassSession.id != s.id,
            ClassSession.start_time < s.end_time, ClassSession.end_time > s.start_time)))
    rows = db.scalars(select(Employee).where(Employee.job == Role.TEACHER, Employee.is_active.is_(True))
                      .order_by(Employee.last_name))
    return [{'id': e.id, 'name': e.full_name, 'branch_id': e.branch_id, 'busy': e.id in busy} for e in rows]
