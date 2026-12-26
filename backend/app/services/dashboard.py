"""The management dashboard (RU13): indicators of each branch side by side, and the series of its charts."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session, selectinload

from ..models import (Branch, CheckIn, ClassSession, ClassStatus, Enrollment, Incident, Machine, MachineStatus, Member,
                      MemberStatus, MovementKind, Payment, Product, StockMovement)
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


class Dashboard(BaseModel):
    since: date
    until: date
    branches: list[BranchKpis]
    daily_checkins: list[dict]       # [{day, <branch name>: n, ...}]
    income_by_month: list[dict]      # [{period, fees, sales}]
    top_products: list[dict]
    members_by_activity: list[dict]


def _percent(part: int, whole: int) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def _kpis(db: Session, f: Filters, branches: list[Branch], members: list[Member]) -> list[BranchKpis]:
    def by_branch(branch, value, *conditions, join=None) -> dict:
        query = select(branch, value)
        if join is not None:
            query = query.join(join)
        return dict(db.execute(query.where(*conditions).group_by(branch)).all())

    paid = paid_periods(db, [m.id for m in members])
    overdue = Counter(m.branch_id for m in members if fee_status(m, paid[m.id], f.until).overdue)
    active = Counter(m.branch_id for m in members)
    given = (ClassSession.day.between(f.since, f.until), ClassSession.status != ClassStatus.CANCELLED)
    fees = by_branch(Payment.branch_id, func.sum(Payment.amount), f.dates(Payment.paid_at), ~Payment.voided)
    sales = by_branch(StockMovement.branch_id, func.sum(SALE_AMOUNT), f.dates(StockMovement.at),
                      StockMovement.kind == MovementKind.SALE)
    entries = by_branch(CheckIn.branch_id, func.count(), f.dates(CheckIn.at), CheckIn.allowed)
    blocked = by_branch(CheckIn.branch_id, func.count(), f.dates(CheckIn.at), ~CheckIn.allowed)
    capacity = by_branch(ClassSession.branch_id, func.sum(ClassSession.capacity), *given)
    enrolled = by_branch(ClassSession.branch_id, func.count(Enrollment.id), *given, join=Enrollment)
    incidents = by_branch(Machine.branch_id, func.count(Incident.id), ~Incident.resolved, join=Incident)
    broken = by_branch(Machine.branch_id, func.count(), Machine.status != MachineStatus.OPERATIONAL)
    return [BranchKpis(
        branch_id=b.id, branch=b.name, active_members=active[b.id], overdue_members=overdue[b.id],
        overdue_rate=_percent(overdue[b.id], active[b.id]), fee_income=fees.get(b.id, 0),
        sales_income=sales.get(b.id, 0), checkins=entries.get(b.id, 0), blocked_checkins=blocked.get(b.id, 0),
        class_occupancy=_percent(enrolled.get(b.id, 0), capacity.get(b.id, 0)), open_incidents=incidents.get(b.id, 0),
        machines_out_of_service=broken.get(b.id, 0)) for b in branches]


def _daily_checkins(db: Session, f: Filters, names: dict[int, str]) -> list[dict]:
    day = func.date(CheckIn.at)
    count = defaultdict(lambda: dict.fromkeys(names.values(), 0))
    for when, branch_id, n in db.execute(select(day, CheckIn.branch_id, func.count())
                                         .where(f.dates(CheckIn.at), CheckIn.allowed, CheckIn.branch_id.in_(names))
                                         .group_by(day, CheckIn.branch_id)):
        count[when][names[branch_id]] = n
    days = (f.since + timedelta(days=i) for i in range((f.until - f.since).days + 1))
    return [{'day': d.isoformat(), **count[d]} for d in days]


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
    branches = list(db.scalars(query.where(Branch.id == f.branch_id) if f.branch_id else query))
    names = {b.id: b.name for b in branches}
    members = list(db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE, Member.branch_id.in_(names))
                              .options(selectinload(Member.status_history), selectinload(Member.activity))))
    units = func.sum(-StockMovement.quantity)
    top = db.execute(select(Product.name, units, func.sum(SALE_AMOUNT)).join(Product)
                     .where(f.dates(StockMovement.at), StockMovement.kind == MovementKind.SALE,
                            StockMovement.branch_id.in_(names))
                     .group_by(Product.name).order_by(units.desc(), Product.name).limit(5))
    return Dashboard(
        since=f.since, until=f.until, branches=_kpis(db, f, branches, members),
        daily_checkins=_daily_checkins(db, f, names), income_by_month=_income_by_month(db, f.until, names),
        top_products=[{'product': p, 'units': int(u), 'income': float(i)} for p, u, i in top],
        members_by_activity=[{'activity': a, 'members': n}
                             for a, n in Counter(m.activity.name for m in members).most_common()])
