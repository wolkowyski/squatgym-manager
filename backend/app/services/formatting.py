"""Argentine formats for amounts and dates in messages, PDFs and CSV files."""
from datetime import date, datetime
from decimal import Decimal

MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre',
          'octubre', 'noviembre', 'diciembre']


def money(amount: Decimal | float | int) -> str:
    """1250.65 -> '$ 1.250,65', with a space that does not break the line."""
    whole, cents = f'{Decimal(amount):,.2f}'.split('.')
    return f"$\u00a0{whole.replace(',', '.')},{cents}"


def fdate(d: date | datetime | None) -> str:
    return d.strftime('%d/%m/%Y') if d else ''


def fdatetime(d: datetime | None) -> str:
    return d.strftime('%d/%m/%Y %H:%M') if d else ''


def fperiod(d: date) -> str:
    """date(2026, 3, 1) -> 'marzo 2026'."""
    return f'{MONTHS[d.month - 1]} {d.year}'
