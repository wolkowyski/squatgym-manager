"""Declaración jurada de salud (2026 design, CU "Completar Declaración Jurada de Salud").

The member answers yes or no to each question. If some answer is yes, the details are
required so the staff knows what to watch for. The latest declaration lasts a year; when
it is missing or older, the entry control shows a warning (it does not block: the medical
certificate is what the ERS requires to come in).
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import HealthDeclaration
from ..schemas import HealthDeclarationOut
from .formatting import fdate

VALID_DAYS = 365

QUESTIONS: dict[str, str] = {
    'heart': '¿Tenés o tuviste alguna enfermedad del corazón?',
    'blood_pressure': '¿Tenés presión alta o baja diagnosticada?',
    'chest_pain': '¿Sentís dolor en el pecho o te falta el aire al hacer actividad física?',
    'fainting': '¿Tuviste desmayos o mareos en el último año?',
    'injuries': '¿Tenés alguna lesión o problema en huesos, articulaciones o columna?',
    'chronic': '¿Tenés diabetes, asma u otra enfermedad crónica?',
    'medication': '¿Tomás alguna medicación en forma habitual?',
    'surgery': '¿Tuviste alguna cirugía en el último año?',
    'pregnancy': '¿Estás embarazada o tuviste un parto en los últimos 6 meses?',
}


def local_day(at) -> date:
    """Day of a stored timestamp in the gym's time zone."""
    return at.astimezone(get_settings().tz).date()


def valid_until(declared_on: date) -> date:
    return declared_on + timedelta(days=VALID_DAYS)


def latest_dates(db: Session, member_ids: list[int]) -> dict[int, date]:
    """Date of the latest declaration of each member (members without one are absent)."""
    if not member_ids:
        return {}
    rows = db.execute(select(HealthDeclaration.member_id, func.max(HealthDeclaration.submitted_at))
                      .where(HealthDeclaration.member_id.in_(member_ids)).group_by(HealthDeclaration.member_id))
    return {member_id: local_day(at) for member_id, at in rows}


def latest(db: Session, member_id: int) -> HealthDeclaration | None:
    return db.scalar(select(HealthDeclaration).where(HealthDeclaration.member_id == member_id)
                     .order_by(HealthDeclaration.submitted_at.desc(), HealthDeclaration.id.desc()).limit(1))


def entry_warning(declared_on: date | None, today: date) -> str | None:
    """Warning for the entry control, or None when the declaration is up to date."""
    if declared_on is None:
        return 'Falta la declaración jurada de salud'
    if valid_until(declared_on) < today:
        return f'La declaración jurada de salud venció el {fdate(valid_until(declared_on))}'
    return None


def flagged(answers: dict) -> list[str]:
    """The questions answered yes, as text (shown to the staff)."""
    return [QUESTIONS[key] for key, value in answers.items() if value and key in QUESTIONS]


def declaration_out(d: HealthDeclaration, today: date) -> HealthDeclarationOut:
    until = valid_until(local_day(d.submitted_at))
    return HealthDeclarationOut(id=d.id, submitted_at=d.submitted_at, valid_until=until, expired=until < today,
                                answers=d.answers, flagged=flagged(d.answers), details=d.details,
                                emergency_contact=d.emergency_contact, emergency_phone=d.emergency_phone,
                                signature=d.signature)
