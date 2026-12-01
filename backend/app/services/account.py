"""A member's account and its state: the State pattern of the 2026 design.

Design (docs/diseno-2026, "Patrones"): the behaviour of an account depends on its
state, so each state is an object that knows its own rules.

    Diseño 2026            Code
    -------------------    ----------------------------
    Cuenta (Context)       Account
    EstadoCuenta (State)   AccountState
    Habilitada             Enabled
    Deudora                Debtor
    Restringida            Restricted
    registrarPago(p)       Account.register_payment(periods)
    verificarVencimiento   Account.check_due_dates()
    permiteIngreso()       Account.allows_entry()
    agregarPago(p)         Account.add_payment(periods)
    setEstado(e)           Account.set_state(state)

The state is not stored in the database. Every time an account is loaded it starts as
Enabled and the due-date transitions run until the state no longer changes. That plays
the role of the "periodic control" in the design, and the state can never disagree with
the payments (for example after a payment is voided, RSW 3.1.4).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, timedelta
from decimal import Decimal
from typing import ClassVar

from ..config import get_settings
from ..models import Member
from .fees import FeeStatus, fee_status
from .formatting import fdate, fperiod, money


class NothingToPay(Exception):
    """registrarPago on an Enabled account: there is no debt (design, table 4.5)."""


class AccountState(ABC):
    """EstadoCuenta: the operations whose behaviour depends on the state."""

    name: ClassVar[str]
    allows_entry: ClassVar[bool]

    @abstractmethod
    def register_payment(self, account: Account, periods: list[date]) -> None:
        ...

    @abstractmethod
    def check_due_dates(self, account: Account) -> None:
        ...

    @abstractmethod
    def entry_notice(self, account: Account) -> tuple[str, str] | None:
        """('block' | 'warning', message) shown at the entry control, or None."""

    def __repr__(self) -> str:
        return self.name


class Enabled(AccountState):
    """Habilitada: no overdue fee."""

    name = 'Habilitada'
    allows_entry = True

    def register_payment(self, account, periods):
        raise NothingToPay('La cuenta está al día: no hay deuda para pagar')

    def check_due_dates(self, account):
        if account.fees.overdue:
            account.set_state(Debtor())

    def entry_notice(self, account):
        fees = account.fees
        if fees.due_soon and fees.next_due:
            return 'warning', f'La cuota vence el {fdate(fees.next_due)}'
        return None


class Debtor(AccountState):
    """Deudora: a fee is overdue, but the member is still within the grace days."""

    name = 'Deudora'
    allows_entry = True

    def register_payment(self, account, periods):
        account.add_payment(periods)
        if not account.fees.overdue:
            account.set_state(Enabled())

    def check_due_dates(self, account):
        if account.days_overdue > account.grace_days:
            account.set_state(Restricted())

    def entry_notice(self, account):
        return 'warning', (f'{_overdue_text(account)}. Puede ingresar hasta el '
                           f'{fdate(account.last_day_allowed)}')


class Restricted(AccountState):
    """Restringida: the debt is older than the grace days, so the entry is blocked."""

    name = 'Restringida'
    allows_entry = False

    def register_payment(self, account, periods):
        account.add_payment(periods)
        if not account.fees.overdue:
            account.set_state(Enabled())

    def check_due_dates(self, account):
        pass  # only a payment takes the account out of this state

    def entry_notice(self, account):
        return 'block', _overdue_text(account)


def _overdue_text(account: Account) -> str:
    months = ', '.join(fperiod(p) for p in account.fees.overdue)
    return f'Cuota vencida: {months} (deuda {money(account.fees.debt)})'


class Account:
    """Cuenta: the member's fees and the state that decides what the account allows."""

    def __init__(self, member: Member, paid: set[date], today: date, grace_days: int | None = None):
        self.member = member
        self.paid = set(paid)
        self.today = today
        self.grace_days = get_settings().debt_grace_days if grace_days is None else grace_days
        self.fees: FeeStatus = fee_status(member, self.paid, today)
        self.state: AccountState = Enabled()
        self.check_due_dates()

    # ---- operations delegated to the state ----------------------------------------
    def register_payment(self, periods: list[date]) -> None:
        self.state.register_payment(self, periods)

    def check_due_dates(self) -> None:
        while True:
            before = self.state
            self.state.check_due_dates(self)
            if self.state is before:
                return

    def allows_entry(self) -> bool:
        return self.state.allows_entry

    def entry_notice(self) -> tuple[str, str] | None:
        return self.state.entry_notice(self)

    # ---- used by the states -----------------------------------------------------
    def add_payment(self, periods: list[date]) -> None:
        self.paid |= set(periods)
        self.fees = fee_status(self.member, self.paid, self.today)

    def set_state(self, state: AccountState) -> None:
        self.state = state

    def summary(self) -> dict:
        return {'name': self.state.name, 'allows_entry': self.allows_entry(), 'days_overdue': self.days_overdue,
                'grace_days': self.grace_days, 'last_day_allowed': self.last_day_allowed}

    # ---- derived data -----------------------------------------------------------------
    @property
    def amount_due(self) -> Decimal:
        return self.fees.debt

    @property
    def days_overdue(self) -> int:
        since = self.fees.overdue_since
        return (self.today - since).days if since else 0

    @property
    def last_day_allowed(self) -> date | None:
        """Last day a debtor can still come in (the end of the grace days)."""
        since = self.fees.overdue_since
        return since + timedelta(days=self.grace_days) if since else None
