"""FastAPI dependencies: database session, current user and permission checks."""
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .permissions import can
from .security import decode_token, password_mark

oauth2_scheme = OAuth2PasswordBearer(tokenUrl='/api/auth/token')

DB = Annotated[Session, Depends(get_db)]


def current_user(db: DB, token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, 'Sesión inválida o vencida',
                                 headers={'WWW-Authenticate': 'Bearer'})
    try:
        payload = decode_token(token)
        user_id, mark = int(payload['sub']), payload['pwd']
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or not user.is_active or mark != password_mark(user.password_hash):
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require(permission: str):
    """Dependency factory: 403 unless the current user's role has the permission."""

    def check(user: CurrentUser) -> User:
        if not can(user.role, permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, 'Tu rol no tiene permiso para esta acción')
        return user

    return check


def get_or_404[T](db: Session, model: type[T], obj_id: int, what: str) -> T:
    obj = db.get(model, obj_id)
    if obj is None:
        raise not_found(what)
    return obj


def not_found(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f'No se encontró {what}')


def conflict(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail)
