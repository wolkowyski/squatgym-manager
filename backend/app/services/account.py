"""A member's account and its state: the State pattern of the 2026 design.

Design (docs/diseno-2026, section 4): the behaviour of an account depends on the
member's financial situation, so each situation is an object that knows its own rules.

    Diseño 2026                   Code
    --------------------------    -----------------------------------
    Cuenta (Context)              Account
    EstadoCuenta (State)          AccountState
    AlDia (ConcreteState)         UpToDate      name "Al día"
    Moroso (ConcreteState)        InArrears     name "Moroso"
    setCuenta(c)                  AccountState(account)
    evaluarPago()                 AccountState.evaluate_payment()
    verificarVencimiento()        AccountState.check_due_dates()
    permiteIngreso()              AccountState.allows_entry()
    Cuenta.cambiarEstado(e)       Account.change_state(state)
    Cuenta.setPago(p)             Account.register_payment(periods)

When a payment is approved the account registers it and asks its state to evaluate it
(Account.register_payment): a member in arrears who paid every overdue fee goes back to
"Al día"; if some overdue fee is still unpaid, the account stays "Moroso".

"Moroso" lets the member in during the grace days (DEBT_GRACE_DAYS) and blocks the entry
after them. The default is 0 days, which is the 2025 rule (RSW 2.1.2): any overdue fee
blocks the entry.

The state is not stored in the database. Every time an account is loaded it starts as
"Al día" and verificarVencimiento runs until the state no longer changes. That plays the
role of the periodic control of the design, and the state can never disagree with the
payments (for example after a payment is voided, RSW 3.1.4).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, timedelta
from decimal import Decimal
from typing import ClassVar

from ..config import get_settings
from ..models import Member
from .fees import FeeStatus, fee_status, last_months
from .formatting import fdate, fperiod, money


class AccountState(ABC):
    """EstadoCuenta: the operations whose behaviour depends on the state. Like in the
    design, each state knows its account (setCuenta), so the operations take no arguments."""

    name: ClassVar[str]

    def __init__(self, account: Account):
        self.account = account

    @abstractmethod
    def evaluate_payment(self) -> None:
        """evaluarPago: after an approved payment, decide whether the state changes."""

    @abstractmethod
    def check_due_dates(self) -> None:
        """verificarVencimiento: decide whether a due date changes the state."""

    @abstractmethod
    def allows_entry(self) -> bool:
        """permiteIngreso: whether the member can come in, given the financial situation."""

    @abstractmethod
    def entry_notice(self) -> tuple[str, str] | None:
        """('block' | 'warning', message) shown at the entry control, or None."""

    def __repr__(self) -> str:
        return self.name


class UpToDate(AccountState):
    """AlDia: no overdue fee."""

    name = 'Al día'

    def evaluate_payment(self):
        pass  # no overdue debt: the account stays up to date

    def check_due_dates(self):
        if self.account.fees.overdue:
            self.account.change_state(InArrears(self.account))

    def allows_entry(self):
        return True

    def entry_notice(self):
        fees = self.account.fees
        if fees.due_soon and fees.next_due:
            return 'warning', f'La cuota vence el {fdate(fees.next_due)}'
        return None


class InArrears(AccountState):
    """Moroso: at least one fee is overdue."""

    name = 'Moroso'

    def evaluate_payment(self):
        if not self.account.fees.overdue:  # the whole overdue debt was paid
            self.account.change_state(UpToDate(self.account))

    def check_due_dates(self):
        pass  # stays in arrears while an overdue fee is unpaid

    def allows_entry(self):
        account = self.account
        return account.days_overdue <= account.grace_days

    def entry_notice(self):
        account = self.account
        months = ', '.join(fperiod(p) for p in account.fees.overdue)
        text = f'Cuota vencida: {months} (deuda {money(account.fees.debt)})'
        if self.allows_entry():
            return 'warning', f'{text}. Puede ingresar hasta el {fdate(account.last_day_allowed)}'
        return 'block', text


class Account:
    """Cuenta: the member's fees and the state that decides what the account allows."""

    def __init__(self, member: Member, paid: set[date], today: date, grace_days: int | None = None):
        self.member = member
        self.paid = set(paid)
        self.today = today
        self.grace_days = get_settings().debt_grace_days if grace_days is None else grace_days
        self.fees: FeeStatus = fee_status(member, self.paid, today)
        self.state: AccountState = UpToDate(self)
        self.check_due_dates()

    def register_payment(self, periods: list[date]) -> None:
        """Registers an approved payment and lets the state evaluate it (design 4.3)."""
        self.paid |= set(periods)
        self.fees = fee_status(self.member, self.paid, self.today)
        self.state.evaluate_payment()

    def check_due_dates(self) -> None:
        while True:
            before = self.state
            self.state.check_due_dates()
            if self.state is before:
                return

    def allows_entry(self) -> bool:
        return self.state.allows_entry()

    def entry_notice(self) -> tuple[str, str] | None:
        return self.state.entry_notice()

    def change_state(self, state: AccountState) -> None:
        """cambiarEstado: called by the states themselves."""
        self.state = state

    def summary(self) -> dict:
        return {'name': self.state.name, 'allows_entry': self.allows_entry(), 'days_overdue': self.days_overdue,
                'grace_days': self.grace_days, 'last_day_allowed': self.last_day_allowed}

    def months(self) -> list[dict]:
        return last_months(self.member, self.paid, self.fees, self.today)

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
        """Last day a member in arrears can still come in (the end of the grace days)."""
        since = self.fees.overdue_since
        return since + timedelta(days=self.grace_days) if since else None
