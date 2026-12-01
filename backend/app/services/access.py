"""Entry control (RSW 1.1.5, RSW 2.1.2, RSW 2.1.3): can this member come in today?"""
from dataclasses import dataclass, field
from datetime import date

from ..config import get_settings
from ..models import Member, MemberStatus
from .account import Account
from .formatting import fdate as _fmt
from .health import entry_warning

NOT_CHECKED = object()


@dataclass
class AccessCheck:
    allowed: bool
    blocks: list[str] = field(default_factory=list)    # reasons that prevent the entry
    warnings: list[str] = field(default_factory=list)  # shown, but the member can come in


def check_access(member: Member, account: Account, today: date, health_declared_on=NOT_CHECKED) -> AccessCheck:
    """health_declared_on: date of the latest health declaration (None if there is none).
    Leaving it out skips that check (unit tests of the other rules)."""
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
        # The account state decides (permiteIngreso in the 2026 design): a debtor within the
        # grace days comes in with a warning, a restricted account is blocked.
        notice = account.entry_notice()
        if notice:
            (blocks if notice[0] == 'block' else warnings).append(notice[1])
    missing = [label for label, value in (('teléfono', member.phone), ('correo', member.email),
                                          ('fecha de nacimiento', member.birth_date)) if not value]
    if missing:
        warnings.append('Faltan datos: ' + ', '.join(missing))
    if health_declared_on is not NOT_CHECKED and member.status == MemberStatus.ACTIVE:
        warning = entry_warning(health_declared_on, today)
        if warning:
            warnings.append(warning)
    return AccessCheck(allowed=not blocks, blocks=blocks, warnings=warnings)
