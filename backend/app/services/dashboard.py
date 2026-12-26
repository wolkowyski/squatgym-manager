"""The management dashboard (RU13): indicators of each branch side by side, and the series of its charts."""
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session, selectinload

from ..models import (Activity, Branch, CheckIn, ClassSession, ClassStatus, Enrollment, Incident, Machine,
                      MachineStatus, Member, MemberStatus, MovementKind, Payment, Product, StockMovement)
from .fees import add_months, fee_status, month_start, paid_periods
from .formatting import fperiod
from .reports import SALE_AMOUNT, Filters

MONTH = literal_column("'month'")  # literal, so SELECT and GROUP BY use the same expression


class BranchKpis(BaseModel):
    branch_id: int
    branch: str
    active_members: int
    overdue_members: int
    overdue_rate: float
    fee_income: Decimal
    sales_income: Decimal
    checkins: int
    blocked_checkins: int
    class_occupancy: float
    open_incidents: int
    machines_out_of_service: int


class BranchBefore(BaseModel):
    """The period of the same length that came before, to see what changed (RSW 13.1.3)."""
    branch_id: int
    fee_income: Decimal
    sales_income: Decimal
    checkins: int
    blocked_checkins: int
    class_occupancy: float


class Dashboard(BaseModel):
    since: date
    until: date
    branches: list[BranchKpis]
    before: list[BranchBefore]
    daily_checkins: list[dict]       # [{day, <branch name>: n, ...}]
    hourly_checkins: list[dict]      # [{weekday, hour, entries}], 0 = Monday
    income_by_month: list[dict]      # [{period, fees, sales}]
    top_products: list[dict]
    members_by_activity: list[dict]  # [{branch_id, activity, members}]
    class_demand: list[dict]         # [{branch, activity, weekday, start, classes, enrolled, capacity}], fullest first


def _percent(part: int, whole: int) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def _by_branch(db: Session, branch, value, *conditions, join=None) -> dict:
    query = select(branch, value)
    if join is not None:
        query = query.join(join)
    return dict(db.execute(query.where(*conditions).group_by(branch)).all())


def _period(db: Session, f: Filters, branch_ids: Iterable[int]) -> dict[int, dict]:
    """What happened in the period, by branch: the figures that can be compared with the period before."""
    given = (ClassSession.day.between(f.since, f.until), ClassSession.status != ClassStatus.CANCELLED)
    fees = _by_branch(db, Payment.branch_id, func.sum(Payment.amount), f.dates(Payment.paid_at), ~Payment.voided)
    sales = _by_branch(db, StockMovement.branch_id, func.sum(SALE_AMOUNT), f.dates(StockMovement.at),
                       StockMovement.kind == MovementKind.SALE)
    entries = _by_branch(db, CheckIn.branch_id, func.count(), f.dates(CheckIn.at), CheckIn.allowed)
    blocked = _by_branch(db, CheckIn.branch_id, func.count(), f.dates(CheckIn.at), ~CheckIn.allowed)
    capacity = _by_branch(db, ClassSession.branch_id, func.sum(ClassSession.capacity), *given)
    enrolled = _by_branch(db, ClassSession.branch_id, func.count(Enrollment.id), *given, join=Enrollment)
    return {b: {'branch_id': b, 'fee_income': fees.get(b, 0), 'sales_income': sales.get(b, 0),
                'checkins': entries.get(b, 0), 'blocked_checkins': blocked.get(b, 0),
                'class_occupancy': _percent(enrolled.get(b, 0), capacity.get(b, 0))} for b in branch_ids}


def _kpis(db: Session, f: Filters, names: dict[int, str], members: list[Member]) -> list[BranchKpis]:
    paid = paid_periods(db, [m.id for m in members])
    overdue = Counter(m.branch_id for m in members if fee_status(m, paid[m.id], f.until).overdue)
    active = Counter(m.branch_id for m in members)
    incidents = _by_branch(db, Machine.branch_id, func.count(Incident.id), ~Incident.resolved, join=Incident)
    broken = _by_branch(db, Machine.branch_id, func.count(), Machine.status != MachineStatus.OPERATIONAL)
    return [BranchKpis(branch=names[b], active_members=active[b], overdue_members=overdue[b],
                       overdue_rate=_percent(overdue[b], active[b]), open_incidents=incidents.get(b, 0),
                       machines_out_of_service=broken.get(b, 0), **figures)
            for b, figures in _period(db, f, names).items()]


def _daily_checkins(db: Session, f: Filters, names: dict[int, str]) -> list[dict]:
    day = func.date(CheckIn.at)
    count = defaultdict(lambda: dict.fromkeys(names.values(), 0))
    for when, branch_id, n in db.execute(select(day, CheckIn.branch_id, func.count())
                                         .where(f.dates(CheckIn.at), CheckIn.allowed, CheckIn.branch_id.in_(names))
                                         .group_by(day, CheckIn.branch_id)):
        count[when][names[branch_id]] = n
    days = (f.since + timedelta(days=i) for i in range((f.until - f.since).days + 1))
    return [{'day': d.isoformat(), **count[d]} for d in days]


def _hourly_checkins(db: Session, f: Filters, names: dict[int, str]) -> list[dict]:
    weekday, hour = func.extract('isodow', CheckIn.at), func.extract('hour', CheckIn.at)
    rows = db.execute(select(weekday, hour, func.count())
                      .where(f.dates(CheckIn.at), CheckIn.allowed, CheckIn.branch_id.in_(names))
                      .group_by(weekday, hour).order_by(weekday, hour))
    return [{'weekday': int(d) - 1, 'hour': int(h), 'entries': n} for d, h, n in rows]


def _class_demand(db: Session, f: Filters, names: dict[int, str]) -> list[dict]:
    """The classes that fill up and the ones with less demand (interview 1), by their place in the week."""
    enrolled = select(func.count()).where(Enrollment.session_id == ClassSession.id).scalar_subquery()
    weekday = func.extract('isodow', ClassSession.day)
    rows = db.execute(select(ClassSession.branch_id, Activity.name, weekday, ClassSession.start_time, func.count(),
                             func.avg(enrolled), func.avg(ClassSession.capacity))
                      .join(Activity, ClassSession.activity_id == Activity.id)
                      .where(ClassSession.day.between(f.since, f.until), ClassSession.status != ClassStatus.CANCELLED,
                             ClassSession.branch_id.in_(names))
                      .group_by(ClassSession.branch_id, Activity.name, weekday, ClassSession.start_time))
    slots = [{'branch': names[b], 'activity': a, 'weekday': int(d) - 1, 'start': t.isoformat(), 'classes': n,
              'enrolled': round(float(e), 1), 'capacity': round(float(c), 1)} for b, a, d, t, n, e, c in rows]
    return sorted(slots, key=lambda s: s['enrolled'] / s['capacity'], reverse=True)


def _income_by_month(db: Session, until: date, names: dict[int, str]) -> list[dict]:
    """The last six months, with the fees and the sales of the kiosk."""
    since = add_months(month_start(until), -5)

    def by_month(moment, value, *conditions) -> dict[date, Decimal]:
        month = func.date_trunc(MONTH, moment)
        return {k.date(): v for k, v in db.execute(select(month, func.sum(value)).where(func.date(moment) >= since,
                                                                                        *conditions).group_by(month))}
    fees = by_month(Payment.paid_at, Payment.amount, ~Payment.voided, Payment.branch_id.in_(names))
    sales = by_month(StockMovement.at, SALE_AMOUNT, StockMovement.kind == MovementKind.SALE,
                     StockMovement.branch_id.in_(names))
    return [{'period': fperiod(m).capitalize(), 'fees': float(fees.get(m, 0)), 'sales': float(sales.get(m, 0))}
            for m in sorted({*fees, *sales})]


def build(db: Session, f: Filters) -> Dashboard:
    query = select(Branch).order_by(Branch.id)
    names = {b.id: b.name for b in db.scalars(query.where(Branch.id == f.branch_id) if f.branch_id else query)}
    members = list(db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE, Member.branch_id.in_(names))
                              .options(selectinload(Member.status_history), selectinload(Member.activity))))
    units = func.sum(-StockMovement.quantity)
    top = db.execute(select(Product.name, units, func.sum(SALE_AMOUNT)).join(Product)
                     .where(f.dates(StockMovement.at), StockMovement.kind == MovementKind.SALE,
                            StockMovement.branch_id.in_(names))
                     .group_by(Product.name).order_by(units.desc(), Product.name).limit(5))
    length = f.until - f.since + timedelta(days=1)
    before = _period(db, Filters(f.since - length, f.until - length, f.branch_id), names)
    return Dashboard(
        since=f.since, until=f.until, branches=_kpis(db, f, names, members),
        before=[BranchBefore(**figures) for figures in before.values()],
        daily_checkins=_daily_checkins(db, f, names), hourly_checkins=_hourly_checkins(db, f, names),
        income_by_month=_income_by_month(db, f.until, names),
        top_products=[{'product': p, 'units': int(u), 'income': float(i)} for p, u, i in top],
        class_demand=_class_demand(db, f, names),
        members_by_activity=[{'branch_id': b, 'activity': a, 'members': n}
                             for (b, a), n in Counter((m.branch_id, m.activity.name) for m in members).most_common()])
