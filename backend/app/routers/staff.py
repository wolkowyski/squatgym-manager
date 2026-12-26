"""Staff, shifts, work days (RU5) and supervised tasks (RSW 10.1.3)."""
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, CurrentUser, conflict, get_or_404, require
from ..models import Branch, Employee, Role, Shift, Task, TaskStatus, User, WorkDay
from ..permissions import can
from ..schemas import (EmployeeBase, EmployeeOut, EmployeeUpdate, ShiftIn, TaskIn, TaskOut, TaskSupervise, TaskUpdate,
                       WorkDayIn, WorkDayOut, WorkDayUpdate)
from ..services.notifications import notify

router = APIRouter(tags=['personal'])
Reader = Annotated[User, Depends(require('staff.read'))]
Writer = Annotated[User, Depends(require('staff.write'))]
FIELDS = ['first_name', 'last_name', 'dni', 'job', 'branch_id', 'phone', 'email', 'is_active', 'performance_notes']
WEEKDAYS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


def _query():
    return select(Employee).options(selectinload(Employee.branch), selectinload(Employee.shifts),
                                    selectinload(Employee.user))


@router.get('/employees', response_model=list[EmployeeOut])
def list_employees(db: DB, _: Reader, branch_id: int | None = None, job: Role | None = None,
                   active: bool | None = True):
    query = _query()
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    if job:
        query = query.where(Employee.job == job)
    if active is not None:
        query = query.where(Employee.is_active.is_(active))
    return db.scalars(query.order_by(Employee.last_name, Employee.first_name)).all()


@router.post('/employees', response_model=EmployeeOut, status_code=201)
def create_employee(body: EmployeeBase, db: DB, user: Writer):
    """RSW 5.1.1."""
    if db.scalar(select(Employee.id).where(Employee.dni == body.dni)):
        raise conflict(f'Ya existe un empleado con DNI {body.dni}')
    get_or_404(db, Branch, body.branch_id, 'la sucursal')
    employee = Employee(**body.model_dump())
    db.add(employee)
    db.flush()
    audit.record(db, user, 'create', 'employee', employee.id, audit.snapshot(employee, FIELDS))
    db.commit()
    return db.scalar(_query().where(Employee.id == employee.id))


@router.patch('/employees/{employee_id}', response_model=EmployeeOut)
def update_employee(employee_id: int, body: EmployeeUpdate, db: DB, user: Writer):
    """RSW 5.1.3: changes are kept in the audit history."""
    employee = get_or_404(db, Employee, employee_id, 'el empleado')
    before = audit.snapshot(employee, FIELDS)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(employee, key, value)
    audit.record(db, user, 'update', 'employee', employee.id, audit.diff(before, audit.snapshot(employee, FIELDS)))
    db.commit()
    return db.scalar(_query().where(Employee.id == employee.id))


@router.put('/employees/{employee_id}/shifts', response_model=EmployeeOut)
def set_shifts(employee_id: int, shifts: list[ShiftIn], db: DB, user: Writer):
    """RSW 5.1.4: replaces the weekly shifts and notifies the employee of the change."""
    employee = get_or_404(db, Employee, employee_id, 'el empleado')
    for s in shifts:
        if s.end_time <= s.start_time:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Cada turno debe terminar después de empezar')
    before = sorted(f'{WEEKDAYS[s.weekday]} {s.start_time:%H:%M}-{s.end_time:%H:%M}' for s in employee.shifts)
    employee.shifts = [Shift(**s.model_dump()) for s in shifts]
    after = sorted(f'{WEEKDAYS[s.weekday]} {s.start_time:%H:%M}-{s.end_time:%H:%M}' for s in shifts)
    if before != after:
        audit.record(db, user, 'shifts', 'employee', employee.id, {'before': before, 'after': after})
        if employee.user:
            notify(db, 'shift_change', 'Cambiaron tus turnos', body='Nuevos turnos: ' + '; '.join(after),
                   user_id=employee.user.id, link='/mi-cuenta')
    db.commit()
    return db.scalar(_query().where(Employee.id == employee.id))


# ---- work days (RSW 5.1.5) ----------------------------------------------------
def _hours(w: WorkDay) -> float | None:
    if w.check_out is None:
        return None
    start, end = datetime.combine(w.day, w.check_in), datetime.combine(w.day, w.check_out)
    return round((end - start).total_seconds() / 3600, 2)


def workday_out(w: WorkDay) -> WorkDayOut:
    return WorkDayOut(id=w.id, employee_id=w.employee_id, employee_name=w.employee.full_name, branch=w.branch.name,
                      day=w.day, check_in=w.check_in, check_out=w.check_out, hours=_hours(w), notes=w.notes,
                      confirmed_at=w.confirmed_at, confirmed_by=w.confirmed_by.full_name if w.confirmed_by else None)


@router.post('/workdays', response_model=WorkDayOut, status_code=201)
def register_workday(body: WorkDayIn, db: DB, user: Annotated[User, Depends(require('workdays.write'))]):
    get_or_404(db, Employee, body.employee_id, 'el empleado')
    if body.check_out and body.check_out <= body.check_in:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La salida debe ser posterior a la entrada')
    workday = WorkDay(**body.model_dump(), registered_by_id=user.id)
    db.add(workday)
    db.flush()
    audit.record(db, user, 'create', 'workday', workday.id, body.model_dump())
    db.commit()
    db.refresh(workday)
    return workday_out(workday)


@router.patch('/workdays/{workday_id}/check-out', response_model=WorkDayOut)
def check_out(workday_id: int, db: DB, user: Annotated[User, Depends(require('workdays.write'))]):
    workday = get_or_404(db, WorkDay, workday_id, 'la jornada')
    if workday.check_out:
        raise conflict('La jornada ya tiene salida registrada')
    if workday.day != today():  # the time of now would be wrong: somebody forgot to mark it
        raise conflict('Es la jornada de otro día: corregila con la hora en que salió')
    workday.check_out = now().time().replace(second=0, microsecond=0)
    audit.record(db, user, 'check_out', 'workday', workday.id, {'check_out': workday.check_out.isoformat()})
    db.commit()
    return workday_out(workday)


# 2026 design, CU "Controlar Asistencia de Profesores" (requisitos 3.1.7a y 3.1.7b): the
# branch manager confirms each record or corrects it; a correction counts as confirmed.
Confirmer = Annotated[User, Depends(require('workdays.confirm'))]


def _check_branch(user: User, workday: WorkDay) -> None:
    if user.role != Role.MANAGER and user.branch_id != workday.branch_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'La jornada es de otra sucursal')


@router.post('/workdays/{workday_id}/confirm', response_model=WorkDayOut)
def confirm_workday(workday_id: int, db: DB, user: Confirmer):
    workday = get_or_404(db, WorkDay, workday_id, 'la jornada')
    _check_branch(user, workday)
    if workday.check_out is None:
        raise conflict('Falta registrar la salida para confirmar la jornada')
    workday.confirmed_at, workday.confirmed_by_id = now(), user.id
    audit.record(db, user, 'confirm', 'workday', workday.id, {})
    db.commit()
    db.refresh(workday)
    return workday_out(workday)


@router.patch('/workdays/{workday_id}', response_model=WorkDayOut)
def correct_workday(workday_id: int, body: WorkDayUpdate, db: DB, user: Confirmer):
    workday = get_or_404(db, WorkDay, workday_id, 'la jornada')
    _check_branch(user, workday)
    changes = body.model_dump(exclude_unset=True)
    check_in = changes.get('check_in', workday.check_in)
    check_out = changes.get('check_out', workday.check_out)
    if check_out is None:
        raise conflict('Falta la hora de salida para confirmar la jornada')
    if check_out <= check_in:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La salida debe ser posterior a la entrada')
    before = {k: getattr(workday, k) for k in changes}
    for key, value in changes.items():
        setattr(workday, key, value)
    workday.confirmed_at, workday.confirmed_by_id = now(), user.id
    audit.record(db, user, 'update', 'workday', workday.id,
                 {k: {'before': str(before[k]) if before[k] is not None else None,
                      'after': str(v) if v is not None else None} for k, v in changes.items()})
    db.commit()
    db.refresh(workday)
    return workday_out(workday)


@router.get('/workdays', response_model=list[WorkDayOut])
def list_workdays(db: DB, _: Reader, employee_id: int | None = None, branch_id: int | None = None,
                  since: date | None = None, until: date | None = None,
                  limit: Annotated[int, Query(le=1000)] = 200):
    """RSW 5.1.2: attendance history of the staff."""
    query = select(WorkDay).options(selectinload(WorkDay.employee), selectinload(WorkDay.branch),
                                    selectinload(WorkDay.confirmed_by))
    if employee_id:
        query = query.where(WorkDay.employee_id == employee_id)
    if branch_id:
        query = query.where(WorkDay.branch_id == branch_id)
    if since:
        query = query.where(WorkDay.day >= since)
    if until:
        query = query.where(WorkDay.day <= until)
    return [workday_out(w) for w in db.scalars(query.order_by(WorkDay.day.desc(), WorkDay.check_in).limit(limit))]


# ---- tasks and supervision (RSW 10.1.3) -------------------------------------
def task_out(t: Task) -> TaskOut:
    return TaskOut(id=t.id, created_by_id=t.created_by_id, title=t.title,
                   description=t.description, branch=t.branch.name,
                   assigned_to_id=t.assigned_to_id, assigned_to=t.assigned_to.full_name,
                   created_by=t.created_by.full_name, due_on=t.due_on, status=t.status, done_at=t.done_at,
                   supervised_by=t.supervised_by.full_name if t.supervised_by else None,
                   supervised_at=t.supervised_at, supervision_note=t.supervision_note)


@router.get('/tasks', response_model=list[TaskOut])
def list_tasks(db: DB, user: CurrentUser, status_: Annotated[TaskStatus | None, Query(alias='status')] = None,
               branch_id: int | None = None):
    """Managers see every task; the rest of the staff only theirs."""
    query = select(Task).options(selectinload(Task.branch), selectinload(Task.assigned_to),
                                 selectinload(Task.created_by), selectinload(Task.supervised_by))
    if not can(user.role, 'tasks.assign'):
        query = query.where(Task.assigned_to_id == user.id)
    if status_:
        query = query.where(Task.status == status_)
    if branch_id:
        query = query.where(Task.branch_id == branch_id)
    return [task_out(t) for t in db.scalars(query.order_by(func.coalesce(Task.due_on, date.max), Task.id))]


@router.post('/tasks', response_model=TaskOut, status_code=201)
def create_task(body: TaskIn, db: DB, user: CurrentUser):
    """A manager assigns it to anyone. The rest write down their own ("Mis tareas del día", prototype 2026)."""
    if user.role == Role.MEMBER or (body.assigned_to_id != user.id and not can(user.role, 'tasks.assign')):
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Solo podés crear tareas para vos')
    assignee = get_or_404(db, User, body.assigned_to_id, 'el usuario')
    if assignee.role == Role.MEMBER:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Las tareas son para el personal')
    task = Task(**body.model_dump(), created_by_id=user.id)
    db.add(task)
    db.flush()
    if assignee.id != user.id:
        notify(db, 'task', f'Nueva tarea: {task.title}', body=task.description, user_id=assignee.id, link='/tareas')
    audit.record(db, user, 'create', 'task', task.id, body.model_dump())
    db.commit()
    db.refresh(task)
    return task_out(task)


def _own_pending_task(db: Session, task_id: int, user: User) -> Task:
    """To change or delete: whoever wrote it, or a manager, and only while nobody did it."""
    task = get_or_404(db, Task, task_id, 'la tarea')
    if task.created_by_id != user.id and not can(user.role, 'tasks.assign'):
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Esa tarea la escribió otra persona')
    if task.status != TaskStatus.PENDING:
        raise conflict('La tarea ya está hecha')
    return task


@router.patch('/tasks/{task_id}', response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, db: DB, user: CurrentUser):
    task, fields = _own_pending_task(db, task_id, user), ['title', 'description', 'due_on']
    before = audit.snapshot(task, fields)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    audit.record(db, user, 'update', 'task', task.id, audit.diff(before, audit.snapshot(task, fields)))
    db.commit()
    return task_out(task)


@router.delete('/tasks/{task_id}', status_code=204)
def delete_task(task_id: int, db: DB, user: CurrentUser):
    task = _own_pending_task(db, task_id, user)
    audit.record(db, user, 'delete', 'task', task.id, {'title': task.title, 'assigned_to': task.assigned_to.full_name})
    db.delete(task)
    db.commit()


@router.post('/tasks/{task_id}/done', response_model=TaskOut)
def complete_task(task_id: int, db: DB, user: CurrentUser):
    task = get_or_404(db, Task, task_id, 'la tarea')
    if task.assigned_to_id != user.id and not can(user.role, 'tasks.assign'):
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'La tarea no está asignada a vos')
    if task.status != TaskStatus.PENDING:
        raise conflict('La tarea ya estaba completada')
    task.status, task.done_at = TaskStatus.DONE, now()
    audit.record(db, user, 'done', 'task', task.id)
    db.commit()
    return task_out(task)


@router.post('/tasks/{task_id}/supervise', response_model=TaskOut)
def supervise_task(task_id: int, body: TaskSupervise, db: DB,
                   user: Annotated[User, Depends(require('tasks.assign'))]):
    """Leaves a record of the supervision (who checked it, when and a note)."""
    task = get_or_404(db, Task, task_id, 'la tarea')
    if task.status != TaskStatus.DONE:
        raise conflict('Solo se supervisan tareas completadas')
    task.status, task.supervised_by_id, task.supervised_at, task.supervision_note = (
        TaskStatus.SUPERVISED, user.id, now(), body.note)
    audit.record(db, user, 'supervise', 'task', task.id, {'note': body.note})
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.get('/staff-users', response_model=list[dict])
def staff_users(db: DB, _: Annotated[User, Depends(require('tasks.assign'))]):
    """Users that can receive tasks."""
    rows = db.scalars(select(User).where(User.is_active.is_(True), User.role != Role.MEMBER).order_by(User.full_name))
    return [{'id': u.id, 'name': u.full_name, 'role': u.role.value, 'branch_id': u.branch_id} for u in rows]
