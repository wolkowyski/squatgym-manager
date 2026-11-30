"""Entry control (RSW 1.1.5, RSW 2.1.2, RSW 2.1.3): can this member come in today?"""
from dataclasses import dataclass, field
from datetime import date

from ..config import get_settings
from ..models import Member, MemberStatus
from .fees import FeeStatus
from .formatting import fdate as _fmt
from .formatting import fperiod, money


@dataclass
class AccessCheck:
    allowed: bool
    blocks: list[str] = field(default_factory=list)    # reasons that prevent the entry
    warnings: list[str] = field(default_factory=list)  # shown, but the member can come in


def check_access(member: Member, fees: FeeStatus, today: date) -> AccessCheck:
    blocks, warnings = [], []
    if member.status != MemberStatus.ACTIVE:
        blocks.append('El socio está dado de baja')
    certificate = member.medical_certificate_until
    if certificate is None:
        blocks.append('No presentó el certificado médico')
    elif certificate < today:
        blocks.append(f'Certificado médico vencido el {_fmt(certificate)}')
    elif (certificate - today).days <= get_settings().warning_days:
        warnings.append(f'El certificado médico vence el {_fmt(certificate)}')
    if member.status == MemberStatus.ACTIVE:
        if fees.overdue:
            months = ', '.join(fperiod(p) for p in fees.overdue)
            blocks.append(f'Cuota vencida: {months} (deuda {money(fees.debt)})')
        elif fees.due_soon and fees.next_due:
            warnings.append(f'La cuota vence el {_fmt(fees.next_due)}')
    missing = [label for label, value in (('teléfono', member.phone), ('correo', member.email),
                                          ('fecha de nacimiento', member.birth_date)) if not value]
    if missing:
        warnings.append('Faltan datos: ' + ', '.join(missing))
    return AccessCheck(allowed=not blocks, blocks=blocks, warnings=warnings)
