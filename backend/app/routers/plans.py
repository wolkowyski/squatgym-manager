"""Class planning, from the teacher screens of the 2026 prototype: Catálogo maestro de
ejercicios, Editor de planes and Planificación de clase.

A teacher works on their own plans and assigns them to their own classes; the manager and
the branch manager can see and change all of them (RSW 14.1: the teacher only manages
their classes).
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit
from ..db import now, today
from ..deps import DB, conflict, get_or_404, not_found, require
from ..models import ClassPlan, ClassPlanItem, ClassSession, ClassStatus, Employee, Exercise, Role, User
from ..schemas import (ClassDetail, ClassPlanAssign, ExerciseIn, ExerciseOut, ExerciseUpdate, PlanIn, PlanItemOut,
                       PlanOut)
from .classes import class_detail, load_class

router = APIRouter(tags=['planificación de clases'])
Reader = Annotated[User, Depends(require('classes.read'))]
Planner = Annotated[User, Depends(require('plans.write'))]


def _teacher_of(user: User) -> int | None:
    return user.employee_id if user.role == Role.TEACHER else None


# ---- catálogo de ejercicios -------------------------------------------------------------
@router.get('/exercises', response_model=list[ExerciseOut])
def list_exercises(db: DB, _: Reader, include_retired: bool = False):
    query = select(Exercise).order_by(Exercise.name)
    if not include_retired:
        query = query.where(Exercise.active.is_(True))
    return list(db.scalars(query))


@router.post('/exercises', response_model=ExerciseOut, status_code=201)
def create_exercise(body: ExerciseIn, db: DB, user: Planner):
    if db.scalar(select(Exercise.id).where(func.lower(Exercise.name) == body.name.lower())):
        raise conflict(f'Ya existe el ejercicio «{body.name}»')
    exercise = Exercise(**body.model_dump())
    db.add(exercise)
    db.flush()
    audit.record(db, user, 'create', 'exercise', exercise.id, body.model_dump())
    db.commit()
    return exercise


@router.patch('/exercises/{exercise_id}', response_model=ExerciseOut)
def update_exercise(exercise_id: int, body: ExerciseUpdate, db: DB, user: Planner):
    """Edits the catalog values, or retires the exercise (active = false). Plans that already
    use it keep their own values."""
    exercise = get_or_404(db, Exercise, exercise_id, 'el ejercicio')
    changes = body.model_dump(exclude_unset=True)
    if 'name' in changes and db.scalar(select(Exercise.id).where(func.lower(Exercise.name) == changes['name'].lower(),
                                                                 Exercise.id != exercise.id)):
        raise conflict(f'Ya existe el ejercicio «{changes["name"]}»')
    for key, value in changes.items():
        setattr(exercise, key, value)
    audit.record(db, user, 'update', 'exercise', exercise.id, changes)
    db.commit()
    return exercise


# ---- planificaciones --------------------------------------------------------------------
def _plans():
    return select(ClassPlan).options(selectinload(ClassPlan.teacher),
                                     selectinload(ClassPlan.items).selectinload(ClassPlanItem.exercise))


def _upcoming(db) -> dict[int, int]:
    """How many scheduled classes use each plan."""
    return dict(db.execute(select(ClassSession.plan_id, func.count()).where(
        ClassSession.plan_id.is_not(None), ClassSession.day >= today(), ClassSession.status == ClassStatus.SCHEDULED)
        .group_by(ClassSession.plan_id)).all())


def plan_out(p: ClassPlan, upcoming: dict[int, int]) -> PlanOut:
    items = [PlanItemOut(position=i.position, exercise_id=i.exercise_id, exercise=i.exercise.name,
                         duration_min=i.duration_min, sets=i.sets, intensity=i.intensity) for i in p.items]
    return PlanOut(id=p.id, name=p.name, teacher_id=p.teacher_id, teacher_name=p.teacher.full_name,
                   updated_at=p.updated_at, items=items, total_minutes=sum(i.duration_min for i in items),
                   upcoming_classes=upcoming.get(p.id, 0))


def _own_plan(db, plan_id: int, user: User) -> ClassPlan:
    plan = db.scalar(_plans().where(ClassPlan.id == plan_id).execution_options(populate_existing=True))
    if plan is None:
        raise not_found('la planificación')
    teacher = _teacher_of(user)
    if teacher is not None and plan.teacher_id != teacher:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Es una planificación de otro profesor')
    return plan


def _items(db, body: PlanIn) -> list[ClassPlanItem]:
    exercises = {e.id: e for e in db.scalars(select(Exercise).where(
        Exercise.id.in_([i.exercise_id for i in body.items])))}
    missing = {i.exercise_id for i in body.items} - set(exercises)
    if missing:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Hay ejercicios que no existen en el catálogo')
    return [ClassPlanItem(position=n, exercise_id=i.exercise_id, duration_min=i.duration_min, sets=i.sets,
                          intensity=i.intensity) for n, i in enumerate(body.items, start=1)]


def _owner(db, user: User, requested: int | None) -> int:
    teacher = _teacher_of(user)
    if teacher is not None:
        return teacher
    if requested is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'Elegí el profesor de la planificación')
    employee = get_or_404(db, Employee, requested, 'el profesor')
    if employee.job != Role.TEACHER:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'El empleado elegido no es profesor')
    return employee.id


@router.get('/plans', response_model=list[PlanOut])
def list_plans(db: DB, user: Planner, teacher_id: int | None = None):
    query = _plans().order_by(ClassPlan.updated_at.desc())
    owner = _teacher_of(user) or teacher_id
    if owner:
        query = query.where(ClassPlan.teacher_id == owner)
    upcoming = _upcoming(db)
    return [plan_out(p, upcoming) for p in db.scalars(query)]


@router.get('/plans/{plan_id}', response_model=PlanOut)
def get_plan(plan_id: int, db: DB, user: Planner):
    return plan_out(_own_plan(db, plan_id, user), _upcoming(db))


@router.post('/plans', response_model=PlanOut, status_code=201)
def create_plan(body: PlanIn, db: DB, user: Planner):
    plan = ClassPlan(name=body.name, teacher_id=_owner(db, user, body.teacher_id), items=_items(db, body),
                     updated_at=now())
    db.add(plan)
    db.flush()
    audit.record(db, user, 'create', 'class_plan', plan.id, {'name': body.name, 'exercises': len(body.items)})
    db.commit()
    return plan_out(_own_plan(db, plan.id, user), _upcoming(db))


@router.put('/plans/{plan_id}', response_model=PlanOut)
def replace_plan(plan_id: int, body: PlanIn, db: DB, user: Planner):
    """Planificación de clase (modificar): the name and the whole ordered list of exercises."""
    plan = _own_plan(db, plan_id, user)
    plan.name, plan.updated_at = body.name, now()
    plan.items.clear()
    db.flush()  # delete the old positions before inserting the new ones (unique plan/position)
    plan.items.extend(_items(db, body))
    audit.record(db, user, 'update', 'class_plan', plan.id, {'name': body.name, 'exercises': len(body.items)})
    db.commit()
    return plan_out(_own_plan(db, plan.id, user), _upcoming(db))


@router.delete('/plans/{plan_id}', status_code=204)
def delete_plan(plan_id: int, db: DB, user: Planner):
    plan = _own_plan(db, plan_id, user)
    upcoming = _upcoming(db).get(plan.id)
    if upcoming:
        raise conflict(f'La planificación está asignada a {upcoming} clase(s) próximas: quitala de esas clases primero')
    audit.record(db, user, 'delete', 'class_plan', plan.id, {'name': plan.name})
    db.delete(plan)
    db.commit()


@router.put('/classes/{class_id}/plan', response_model=ClassDetail)
def assign_plan(class_id: int, body: ClassPlanAssign, db: DB, user: Planner):
    """Assigns a plan to a class (or removes it). A teacher only on their own classes and with
    their own plans."""
    session = load_class(db, class_id)
    teacher = _teacher_of(user)
    if teacher is not None and session.teacher_id != teacher:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Solo podés planificar tus clases')
    if body.plan_id is not None:
        plan = _own_plan(db, body.plan_id, user)
        if session.teacher_id is not None and plan.teacher_id != session.teacher_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'La planificación es de otro profesor')
    session.plan_id = body.plan_id
    audit.record(db, user, 'plan', 'class', session.id, {'plan_id': body.plan_id})
    db.commit()
    return class_detail(load_class(db, session.id))
