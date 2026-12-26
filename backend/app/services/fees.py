"""Monthly fees: which periods a member owes and whether the fee is up to date (RU3, RSW 2.1.2).

Rules (documented in docs/modelo.md):
- A member pays one period per month. The fee of month M is due on day `fee_due_day` of M.
- The member owes every month since the last time they became active (re-enrolment after a
  "baja" starts a new billing period), up to the current one.
- A period is overdue once its due date has passed and it was not paid (voided payments do
  not count). Any overdue period blocks the entry to the gym.
- The first month of an enrolment is due on the day the member joins if that is after the
  usual due day (the first fee is paid at the front desk when signing up).
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Member, MemberStatus, MemberStatusChange, Payment


def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, months: int) -> date:
    total = d.year * 12 + (d.month - 1) + months
    return date(total // 12, total % 12 + 1, 1)


def due_date(period: date) -> date:
    return period.replace(day=get_settings().fee_due_day)


def months_between(first: date, last: date) -> list[date]:
    periods, current = [], month_start(first)
    while current <= month_start(last):
        periods.append(current)
        current = add_months(current, 1)
    return periods


@dataclass
class FeeStatus:
    up_to_date: bool
    overdue: list[date] = field(default_factory=list)
    pending: list[date] = field(default_factory=list)  # not paid yet, not overdue (current month before its due day)
    due_soon: bool = False
    next_due: date | None = None  # next due date that has not passed yet
    debt: Decimal = Decimal('0')
    paid_until: date | None = None  # last consecutive paid period
    overdue_fee: Decimal = Decimal('0')  # what each overdue month costs, with its surcharge
    overdue_since: date | None = None  # due date of the oldest unpaid period that is overdue


def billing_start(member: Member) -> date:
    """Start of the current enrolment: the last time the member became active."""
    starts = [c.at for c in member.status_history if c.status == MemberStatus.ACTIVE]
    return max(starts) if starts else member.joined_on


def amount_for(member: Member, overdue: bool) -> Decimal:
    """What a month costs today: the fee of the activity, plus the surcharge if its due date passed."""
    surcharge = get_settings().late_fee_percent if overdue else 0
    return (member.activity.monthly_fee * (100 + surcharge) / 100).quantize(Decimal('0.01'))


def paid_periods(db: Session, member_ids: list[int]) -> dict[int, set[date]]:
    rows = db.execute(select(Payment.member_id, Payment.period)
                      .where(Payment.member_id.in_(member_ids), Payment.voided.is_(False))).all()
    result: dict[int, set[date]] = {mid: set() for mid in member_ids}
    for member_id, period in rows:
        result[member_id].add(period)
    return result


def fee_status(member: Member, paid: set[date], today: date) -> FeeStatus:
    if member.status != MemberStatus.ACTIVE:
        return FeeStatus(up_to_date=False)
    settings = get_settings()
    start = billing_start(member)

    def due(p: date) -> date:
        return max(due_date(p), start) if p == month_start(start) else due_date(p)

    owed = [p for p in months_between(start, today) if p not in paid]
    overdue = [p for p in owed if today > due(p)]
    pending = [p for p in owed if p not in overdue]
    due_soon = any(0 <= (due(p) - today).days <= settings.warning_days for p in pending)
    paid_until = None
    period = month_start(today)  # the current month, or the last one paid in advance
    if period in paid:
        while add_months(period, 1) in paid:
            period = add_months(period, 1)
        paid_until = period
    elif add_months(period, -1) in paid:
        paid_until = add_months(period, -1)
    return FeeStatus(
        up_to_date=not overdue, overdue=overdue, pending=pending, due_soon=due_soon,
        next_due=due(pending[0]) if pending else due_date(add_months(period, 1)),
        debt=amount_for(member, overdue=True) * len(overdue), paid_until=paid_until,
        overdue_since=due(overdue[0]) if overdue else None, overdue_fee=amount_for(member, overdue=True),
    )


def last_months(member: Member, paid: set[date], fees: FeeStatus, today: date, n: int = 12) -> list[dict]:
    """The last months, one by one, for the strip of the account: paid, overdue, pending or not charged (before the
    enrolment, or while the member was away)."""
    states = {p: state for state, periods in (('overdue', fees.overdue), ('pending', fees.pending), ('paid', paid))
              for p in periods}
    first = add_months(month_start(today), 1 - n)
    return [{'period': p, 'state': states.get(p, 'none')} for p in months_between(first, today)]


def record_status_change(db: Session, member: Member, status: MemberStatus, at: date, reason: str | None) -> None:
    member.status = status
    db.add(MemberStatusChange(member=member, status=status, at=at, reason=reason))
