"""Card checks and the financial entity of the CU "Realizar Pago" (2026 design).

The use case talks to an external actor, the "Sistema de la Entidad Financiera", which
approves or rejects each charge. This module has a simulated one so the whole flow can be
used and tested without a real payment provider. Swapping it for a real integration only
means another class with the same `charge` method (see `FinancialEntity`).

Test cards of the simulated entity (any name, any future expiry, any CVV):
    4242 4242 4242 4242   approved
    5555 5555 5555 4444   approved
    4000 0000 0000 0002   rejected: the issuer declines the card
    4000 0000 0000 9995   rejected: insufficient funds
"""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class Card:
    number: str
    holder: str
    expiry: str
    cvv: str

    @property
    def digits(self) -> str:
        return re.sub(r'[\s-]', '', self.number)

    @property
    def last4(self) -> str:
        return self.digits[-4:]


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def card_errors(card: Card, today: date) -> dict[str, str]:
    """Step 10 of the use case: the system checks the card data before sending it."""
    errors: dict[str, str] = {}
    digits = card.digits
    if not digits.isdigit() or not 13 <= len(digits) <= 19 or not luhn_ok(digits):
        errors['number'] = 'El número de tarjeta no es válido'
    if len(re.sub(r'[^A-Za-zÀ-ÿ]', '', card.holder)) < 3:
        errors['holder'] = 'Ingresá el nombre como figura en la tarjeta'
    match = re.fullmatch(r'\s*(\d{1,2})\s*/\s*(\d{2}|\d{4})\s*', card.expiry)
    if not match or not 1 <= int(match[1]) <= 12:
        errors['expiry'] = 'El vencimiento tiene que tener el formato MM/AA'
    else:
        month, year = int(match[1]), int(match[2])
        year += 2000 if year < 100 else 0
        if (year, month) < (today.year, today.month):
            errors['expiry'] = 'La tarjeta está vencida'
    if not re.fullmatch(r'\d{3,4}', card.cvv.strip()):
        errors['cvv'] = 'El código de seguridad tiene 3 o 4 dígitos'
    return errors


@dataclass(frozen=True)
class ChargeResult:
    approved: bool
    transaction_id: str | None = None
    authorization_code: str | None = None
    reason: str | None = None  # why it was rejected


class FinancialEntity(Protocol):
    def charge(self, card: Card, amount: Decimal, description: str) -> ChargeResult: ...


class SimulatedFinancialEntity:
    """Approves every valid card except the documented test cards that are rejected."""

    REJECTED = {
        '4000000000000002': 'La entidad emisora rechazó la tarjeta',
        '4000000000009995': 'Fondos insuficientes',
    }

    def charge(self, card: Card, amount: Decimal, description: str) -> ChargeResult:
        reason = self.REJECTED.get(card.digits)
        if reason:
            return ChargeResult(approved=False, reason=reason)
        return ChargeResult(approved=True, transaction_id='TX' + secrets.token_hex(5).upper(),
                            authorization_code=f'{secrets.randbelow(10**6):06d}')


def get_financial_entity() -> FinancialEntity:
    return SimulatedFinancialEntity()
