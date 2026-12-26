"""Passwords (Argon2) and access tokens (JWT, HS256). RNF 1.11."""
from datetime import timedelta
from hashlib import sha256

import jwt
from pwdlib import PasswordHash

from .config import get_settings
from .db import now
from .models import User

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


def password_mark(password_hash: str) -> str:
    """Goes in the token, so a new password closes the sessions opened with the old one."""
    return sha256(password_hash.encode()).hexdigest()[:16]


def create_token(user: User) -> str:
    settings = get_settings()
    issued = now()
    payload = {'sub': str(user.id), 'role': user.role.value, 'pwd': password_mark(user.password_hash), 'iat': issued,
               'exp': issued + timedelta(minutes=settings.jwt_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm='HS256')


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().jwt_secret, algorithms=['HS256'])
