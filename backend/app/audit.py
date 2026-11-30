"""RNF 1.5: record of critical actions (create, update, void, delete, login, search)."""
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum

from sqlalchemy.orm import Session

from .models import AuditLog, User


def _plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def snapshot(obj, fields) -> dict:
    return {f: _plain(getattr(obj, f)) for f in fields}


def diff(before: dict, after: dict) -> dict:
    """{field: [old, new]} for the fields that changed."""
    return {k: [before.get(k), v] for k, v in after.items() if before.get(k) != v}


def record(db: Session, user: User | None, action: str, entity: str, entity_id: int | None = None,
           detail: dict | None = None) -> None:
    """Adds the entry to the current transaction: it is saved only if the change is committed."""
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity=entity, entity_id=entity_id,
                    detail={k: _plain(v) for k, v in (detail or {}).items()}))
