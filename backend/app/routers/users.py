"""User accounts, roles and the audit log (RU10, RNF 1.5, RNF 1.6)."""
import secrets
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select

from .. import audit
from ..deps import DB, conflict, get_or_404, require
from ..models import AuditLog, Role, User
from ..schemas import AuditOut, Page, TemporaryPassword, UserCreate, UserOut, UserUpdate
from ..security import hash_password

router = APIRouter(tags=['usuarios'])
Manager = Annotated[User, Depends(require('users.manage'))]
FIELDS = ['username', 'full_name', 'role', 'branch_id', 'employee_id', 'is_active']


def _guard(actor: User, role: Role | None) -> None:
    # A branch manager cannot create or promote users to management.
    if actor.role != Role.MANAGER and role == Role.MANAGER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, 'Solo gerencia puede asignar el rol de gerencia')
    # Portal accounts belong to a member, so they are created from the member's page.
    if role == Role.MEMBER:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            'El acceso de un socio se crea desde su ficha (Dar acceso al portal)')


@router.get('/users', response_model=list[UserOut])
def list_users(db: DB, _: Manager):
    return db.scalars(select(User).where(User.role != Role.MEMBER).order_by(User.full_name)).all()


@router.post('/users', response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: DB, actor: Manager):
    _guard(actor, body.role)
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise conflict('Ya existe un usuario con ese nombre')
    user = User(**body.model_dump(exclude={'password'}), password_hash=hash_password(body.password),
                must_change_password=True)
    db.add(user)
    db.flush()
    audit.record(db, actor, 'create', 'user', user.id, audit.snapshot(user, FIELDS))
    db.commit()
    return user


@router.patch('/users/{user_id}', response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: DB, actor: Manager):
    user = get_or_404(db, User, user_id, 'Usuario')
    if user.role == Role.MEMBER:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, 'El acceso de un socio se administra desde su ficha')
    _guard(actor, body.role or (user.role if user.role == Role.MANAGER else None))
    before = audit.snapshot(user, FIELDS)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    audit.record(db, actor, 'update', 'user', user.id, audit.diff(before, audit.snapshot(user, FIELDS)))
    db.commit()
    return user


@router.post('/users/{user_id}/reset-password', response_model=TemporaryPassword)
def reset_password(user_id: int, db: DB, actor: Manager):
    """RSW 10.1.5: generates a temporary password that must be changed at the next login."""
    user = get_or_404(db, User, user_id, 'Usuario')
    _guard(actor, user.role)
    temporary = secrets.token_urlsafe(9)
    user.password_hash = hash_password(temporary)
    user.must_change_password = True
    audit.record(db, actor, 'password_reset', 'user', user.id)
    db.commit()
    return TemporaryPassword(temporary_password=temporary)


@router.get('/audit', response_model=Page[AuditOut])
def audit_log(db: DB, _: Annotated[User, Depends(require('audit.read'))],
              entity: str | None = None, entity_id: int | None = None, user_id: int | None = None,
              action: str | None = None, since: date | None = None, until: date | None = None,
              limit: Annotated[int, Query(le=500)] = 100, offset: int = 0):
    query = select(AuditLog)
    if entity:
        query = query.where(AuditLog.entity == entity)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)
    if user_id is not None:
        query = query.where(AuditLog.user_id == user_id)
    if action:
        query = query.where(AuditLog.action == action)
    if since:
        query = query.where(func.date(AuditLog.at) >= since)
    if until:
        query = query.where(func.date(AuditLog.at) <= until)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(AuditLog.at.desc(), AuditLog.id.desc()).limit(limit).offset(offset))
    return Page[AuditOut](total=total, items=[
        AuditOut(id=r.id, at=r.at, user=r.user.full_name if r.user else None, action=r.action, entity=r.entity,
                 entity_id=r.entity_id, detail=r.detail) for r in rows])
