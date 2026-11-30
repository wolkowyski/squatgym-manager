"""Passwords (Argon2) and access tokens (JWT, HS256). RNF 1.11."""
from datetime import timedelta

import jwt
from pwdlib import PasswordHash

from .config import get_settings
from .db import now

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


def create_token(user_id: int, role: str) -> str:
    settings = get_settings()
    issued = now()
    payload = {'sub': str(user_id), 'role': role, 'iat': issued,
               'exp': issued + timedelta(minutes=settings.jwt_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm='HS256')


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().jwt_secret, algorithms=['HS256'])
