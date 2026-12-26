"""Login, current user, password change and notification preferences (RNF 1.11, RSW 10.1.5, RSW 11.1.3)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from .. import audit
from ..db import now
from ..deps import DB, CurrentUser
from ..models import User
from ..permissions import permissions_for
from ..schemas import Me, PasswordChange, Preferences, Profile, Token
from ..security import create_token, hash_password, verify_password
from ..services.throttle import logins

router = APIRouter(prefix='/auth', tags=['auth'])


def me_out(user: User) -> Me:
    return Me.model_validate({**{c: getattr(user, c) for c in Me.model_fields if hasattr(user, c)},
                              'permissions': permissions_for(user.role),
                              'branch_name': user.branch.name if user.branch else None,
                              'phone': user.employee.phone if user.employee else None,
                              'email': user.employee.email if user.employee else None})


@router.post('/token', response_model=Token)
def login(request: Request, db: DB, form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    username, address = form.username.strip().lower(), request.client.host if request.client else ''
    minutes = logins.minutes_to_wait(address, username, now())
    if minutes:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, 'Hubo varios intentos con una contraseña incorrecta. '
                            f'Probá de nuevo en {minutes} minuto{"s" if minutes > 1 else ""}',
                            headers={'Retry-After': str(minutes * 60)})
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        if logins.failed(address, username, now()) and user:
            audit.record(db, None, 'login_blocked', 'user', user.id, {'username': username, 'address': address})
            db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, 'Usuario o contraseña incorrectos')
    logins.succeeded(address, username)
    audit.record(db, user, 'login', 'user', user.id)
    db.commit()
    return Token(access_token=create_token(user))


@router.get('/me', response_model=Me)
def me(user: CurrentUser):
    return me_out(user)


@router.post('/password', response_model=Token)
def change_password(body: PasswordChange, user: CurrentUser, db: DB):
    """Closes every open session; the answer has the token to go on with this one."""
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, 'La contraseña actual no es correcta')
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    audit.record(db, user, 'password_change', 'user', user.id)
    db.commit()
    return Token(access_token=create_token(user))


@router.put('/profile', response_model=Me)
def set_profile(body: Profile, user: CurrentUser, db: DB):
    if user.employee is None:
        raise HTTPException(status.HTTP_409_CONFLICT, 'Tus datos se cambian en recepción')
    before = audit.snapshot(user.employee, ['phone', 'email'])
    user.employee.phone, user.employee.email = body.phone or None, body.email
    audit.record(db, user, 'update', 'employee', user.employee_id,
                 audit.diff(before, audit.snapshot(user.employee, ['phone', 'email'])))
    db.commit()
    return me_out(user)


@router.put('/preferences', response_model=Me)
def set_preferences(body: Preferences, user: CurrentUser, db: DB):
    user.preferences = body.model_dump()
    audit.record(db, user, 'update', 'user_preferences', user.id, body.model_dump())
    db.commit()
    return me_out(user)
