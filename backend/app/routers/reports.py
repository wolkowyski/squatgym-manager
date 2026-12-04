"""Reports and the management dashboard (RU8, RU13): filters, CSV and PDF export, history."""
import csv
import io
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session, selectinload

from ..db import today
from ..deps import DB, require
from ..models import (Activity, Branch, CheckIn, ClassSession, ClassStatus, Employee, Enrollment, GeneratedReport,
                      Incident, Machine, Maintenance, Member, MemberStatus, MovementKind, Payment, Product,
                      StockMovement, User, WorkDay)
from ..permissions import can
from ..services import pdf
from ..services.fees import add_months, fee_status, month_start, paid_periods
from ..services.formatting import fdate, fdatetime, fperiod, money

router = APIRouter(prefix='/reports', tags=['informes'])
MONTH = literal_column("'month'")  # literal, so SELECT and GROUP BY use the same expression
# What a sale line earned: quantity times the list price, minus its share of a coupon.
SALE_AMOUNT = -StockMovement.quantity * StockMovement.unit_price - func.coalesce(StockMovement.discount, 0)
Reader = Annotated[User, Depends(require('reports.read'))]
Kind = Literal['attendance', 'payments', 'debtors', 'sales', 'purchase_trends', 'transfers', 'classes', 'machines',
               'staff', 'sales_by_branch', 'monthly_classes']
TITLES = {
    'attendance': 'Asistencia de socios', 'payments': 'Pagos de cuotas', 'debtors': 'Socios con cuota vencida',
    'sales': 'Ventas del kiosco', 'purchase_trends': 'Tendencias de compra de socios',
    'transfers': 'Transferencias de stock entre sucursales', 'classes': 'Clases y asistencia por actividad',
    'machines': 'Estado y mantenimiento de equipos', 'staff': 'Asistencia y desempeño del personal',
    # The two layouts of the TPI 1 of Diseño de Sistemas 2026 (docs/diseno-2026/tpi-1).
    'sales_by_branch': 'Cantidad de ventas por sucursal', 'monthly_classes': 'Clases del período',
}


class Report(BaseModel):
    kind: str
    title: str
    subtitle: str
    columns: list[str]
    rows: list[list]
    totals: list | None = None
    emphasis: list[int] = []  # indexes of subtotal rows (grouped reports), shown in bold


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


def _range(since: date | None, until: date | None) -> tuple[date, date]:
    until = until or today()
    return since or until - timedelta(days=29), until


def _branch_scope(user: User, branch_id: int | None) -> int | None:
    """A branch manager sees their own branch; management can choose or see all (RSW 13.1.3)."""
    if not can(user.role, 'dashboard.all_branches') and user.branch_id:
        return user.branch_id
    return branch_id


@router.get('/dashboard', response_model=Dashboard)
def dashboard(db: DB, user: Reader, since: date | None = None, until: date | None = None,
              branch_id: int | None = None):
    """RSW 13.1.1 / 13.1.3: consolidated indicators, comparing branches and periods."""
    since, until = _range(since, until)
    branch_id = _branch_scope(user, branch_id)
    branches = list(db.scalars(select(Branch).where(Branch.id == branch_id) if branch_id else select(Branch)))
    ids = [b.id for b in branches]
    members = list(db.scalars(select(Member).where(Member.status == MemberStatus.ACTIVE, Member.branch_id.in_(ids))
                              .options(selectinload(Member.status_history), selectinload(Member.activity))))
    paid = paid_periods(db, [m.id for m in members]) if members else {}
    overdue = Counter(m.branch_id for m in members if fee_status(m, paid[m.id], until).overdue)
    active = Counter(m.branch_id for m in members)

    def by_branch(query):
        return dict(db.execute(query).all())

    in_range = lambda col: func.date(col).between(since, until)  # noqa: E731
    fees = by_branch(select(Payment.branch_id, func.sum(Payment.amount))
                     .where(in_range(Payment.paid_at), Payment.voided.is_(False)).group_by(Payment.branch_id))
    sales = by_branch(select(StockMovement.branch_id, func.sum(SALE_AMOUNT))
                      .where(in_range(StockMovement.at), StockMovement.kind == MovementKind.SALE)
                      .group_by(StockMovement.branch_id))
    checkins = by_branch(select(CheckIn.branch_id, func.count()).where(in_range(CheckIn.at), CheckIn.allowed)
                         .group_by(CheckIn.branch_id))
    blocked = by_branch(select(CheckIn.branch_id, func.count()).where(in_range(CheckIn.at), ~CheckIn.allowed)
                        .group_by(CheckIn.branch_id))
    capacity = by_branch(select(ClassSession.branch_id, func.sum(ClassSession.capacity))
                         .where(ClassSession.day.between(since, until), ClassSession.status != ClassStatus.CANCELLED)
                         .group_by(ClassSession.branch_id))
    enrolled = by_branch(select(ClassSession.branch_id, func.count(Enrollment.id)).join(Enrollment)
                         .where(ClassSession.day.between(since, until), ClassSession.status != ClassStatus.CANCELLED)
                         .group_by(ClassSession.branch_id))
    incidents = by_branch(select(Machine.branch_id, func.count(Incident.id)).join(Incident)
                          .where(Incident.resolved.is_(False)).group_by(Machine.branch_id))
    broken = by_branch(select(Machine.branch_id, func.count()).where(Machine.status != 'operational')
                       .group_by(Machine.branch_id))

    kpis = [BranchKpis(
        branch_id=b.id, branch=b.name, active_members=active[b.id], overdue_members=overdue[b.id],
        overdue_rate=round(overdue[b.id] / active[b.id] * 100, 1) if active[b.id] else 0.0,
        fee_income=fees.get(b.id) or Decimal(0), sales_income=sales.get(b.id) or Decimal(0),
        checkins=checkins.get(b.id, 0), blocked_checkins=blocked.get(b.id, 0),
        class_occupancy=round((enrolled.get(b.id, 0) / capacity[b.id]) * 100, 1) if capacity.get(b.id) else 0.0,
        open_incidents=incidents.get(b.id, 0), machines_out_of_service=broken.get(b.id, 0)) for b in branches]

    names = {b.id: b.name for b in branches}
    daily = defaultdict(lambda: {n: 0 for n in names.values()})
    for day, bid, n in db.execute(select(func.date(CheckIn.at), CheckIn.branch_id, func.count())
                                  .where(in_range(CheckIn.at), CheckIn.allowed, CheckIn.branch_id.in_(ids))
                                  .group_by(func.date(CheckIn.at), CheckIn.branch_id)):
        daily[day][names[bid]] = n
    days = [since + timedelta(days=i) for i in range((until - since).days + 1)]
    daily_rows = [{'day': d.isoformat(), **daily[d]} for d in days]

    six_months = add_months(month_start(until), -5)
    fee_months = dict(db.execute(select(func.date_trunc(MONTH, Payment.paid_at), func.sum(Payment.amount))
                                 .where(func.date(Payment.paid_at) >= six_months, Payment.voided.is_(False),
                                        Payment.branch_id.in_(ids))
                                 .group_by(func.date_trunc(MONTH, Payment.paid_at))).all())
    sale_months = dict(db.execute(select(func.date_trunc(MONTH, StockMovement.at),
                                         func.sum(SALE_AMOUNT))
                                  .where(func.date(StockMovement.at) >= six_months,
                                         StockMovement.kind == MovementKind.SALE, StockMovement.branch_id.in_(ids))
                                  .group_by(func.date_trunc(MONTH, StockMovement.at))).all())
    months = sorted({k.date() for k in [*fee_months, *sale_months]})
    income = [{'period': fperiod(m).capitalize(),
               'fees': float(next((v for k, v in fee_months.items() if k.date() == m), 0) or 0),
               'sales': float(next((v for k, v in sale_months.items() if k.date() == m), 0) or 0)} for m in months]

    top = db.execute(select(Product.name, func.sum(-StockMovement.quantity), func.sum(SALE_AMOUNT))
                     .join(Product).where(in_range(StockMovement.at), StockMovement.kind == MovementKind.SALE,
                                          StockMovement.branch_id.in_(ids))
                     .group_by(Product.name).order_by(func.sum(-StockMovement.quantity).desc()).limit(5))
    by_activity = Counter(m.activity.name for m in members)
    return Dashboard(
        since=since, until=until, branches=kpis, daily_checkins=daily_rows, income_by_month=income,
        top_products=[{'product': p, 'units': int(u), 'income': float(i)} for p, u, i in top],
        members_by_activity=[{'activity': a, 'members': n} for a, n in by_activity.most_common()])


# ---- tabular reports ----------------------------------------------------------
def _build(db: Session, kind: str, since: date, until: date, branch_id: int | None,
           activity_id: int | None) -> Report:
    branch_name = db.get(Branch, branch_id).name if branch_id else 'todas las sucursales'
    subtitle = f'Del {fdate(since)} al {fdate(until)} · {branch_name}'
    in_range = lambda col: func.date(col).between(since, until)  # noqa: E731
    rows, totals, emphasis = [], None, []

    if kind == 'sales_by_branch':
        # Layout "Cantidad de ventas por sucursal" (TPI 1): branch, then product type, then
        # product, with a total per type, per branch and the general total (Warnier diagram).
        query = (select(Branch.name, Product.category, Product.name, func.max(StockMovement.unit_price),
                        func.sum(-StockMovement.quantity), func.sum(SALE_AMOUNT))
                 .select_from(StockMovement).join(Product).join(Branch)
                 .where(in_range(StockMovement.at), StockMovement.kind == MovementKind.SALE)
                 .group_by(Branch.name, Product.category, Product.name)
                 .order_by(Branch.name, Product.category, Product.name))
        if branch_id:
            query = query.where(StockMovement.branch_id == branch_id)
        categories = {'drink': 'Bebidas', 'supplement': 'Suplementos', 'clothing': 'Indumentaria', 'other': 'Otros'}
        columns = ['Sucursal', 'Tipo de producto', 'Producto', 'Precio unitario', 'Cantidad vendida', 'Total']
        data = db.execute(query).all()
        grand_units, grand_total = 0, Decimal(0)
        for branch in dict.fromkeys(r[0] for r in data):
            branch_units, branch_total = 0, Decimal(0)
            for category in dict.fromkeys(r[1] for r in data if r[0] == branch):
                lines = [r for r in data if r[0] == branch and r[1] == category]
                for _, _, product, price, units, total in lines:
                    rows.append([branch, categories.get(category, category), product, money(price), int(units),
                                 money(total)])
                units, total = sum(int(r[4]) for r in lines), sum((r[5] for r in lines), Decimal(0))
                emphasis.append(len(rows))
                rows.append(['', f'Total {categories.get(category, category).lower()}', '', '', units, money(total)])
                branch_units, branch_total = branch_units + units, branch_total + total
            emphasis.append(len(rows))
            rows.append([f'Total {branch}', '', '', '', branch_units, money(branch_total)])
            grand_units, grand_total = grand_units + branch_units, grand_total + branch_total
        totals = ['Total general', '', '', '', grand_units, money(grand_total)]
    elif kind == 'monthly_classes':
        # Layout "Listado de todas las clases de un mes" (TPI 1): each class with how many days
        # a week it is given, the teacher and the students per class.
        query = (select(ClassSession).options(selectinload(ClassSession.activity), selectinload(ClassSession.branch),
                                              selectinload(ClassSession.teacher),
                                              selectinload(ClassSession.enrollments))
                 .where(ClassSession.day.between(since, until), ClassSession.status != ClassStatus.CANCELLED))
        if branch_id:
            query = query.where(ClassSession.branch_id == branch_id)
        if activity_id:
            query = query.where(ClassSession.activity_id == activity_id)
        groups: dict[tuple, list[ClassSession]] = defaultdict(list)
        for s in db.scalars(query):
            groups[(s.activity.name, s.branch.name, s.teacher.full_name if s.teacher else 'Sin profesor')].append(s)
        weeks = max(((until - since).days + 1) / 7, 1)
        columns = ['Clase', 'Sucursal', 'Días por semana', 'Días', 'Profesor que dicta', 'Clases', 'Alumnos por clase']
        days = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']
        for (activity, branch, teacher), sessions in sorted(groups.items()):
            weekdays = sorted({s.day.weekday() for s in sessions})
            per_class = sum(len(s.enrollments) for s in sessions) / len(sessions)
            rows.append([activity, branch, round(len(sessions) / weeks) or 1, ', '.join(days[d] for d in weekdays),
                         teacher, len(sessions), f'{per_class:.1f}'])
        totals = ['Cantidad de clases', '', '', '', '', sum(r[5] for r in rows), '']

    elif kind == 'attendance':
        query = (select(CheckIn).join(Member).where(in_range(CheckIn.at))
                 .options(selectinload(CheckIn.member).selectinload(Member.activity), selectinload(CheckIn.branch),
                          selectinload(CheckIn.registered_by)).order_by(CheckIn.at))
        if branch_id:
            query = query.where(CheckIn.branch_id == branch_id)
        if activity_id:
            query = query.where(Member.activity_id == activity_id)
        items = list(db.scalars(query))
        columns = ['Fecha y hora', 'Socio', 'DNI', 'Actividad', 'Sucursal', 'Resultado', 'Motivo', 'Registró']
        rows = [[fdatetime(c.at), f'{c.member.last_name}, {c.member.first_name}', c.member.dni,
                 c.member.activity.name, c.branch.name, 'Ingresó' if c.allowed else 'Bloqueado',
                 '; '.join(c.reasons), c.registered_by.full_name] for c in items]
        totals = ['Total', f'{sum(c.allowed for c in items)} ingresos', '', '', '',
                  f'{sum(not c.allowed for c in items)} bloqueos', '', '']
    elif kind == 'payments':
        query = (select(Payment).join(Member).where(in_range(Payment.paid_at))
                 .options(selectinload(Payment.member), selectinload(Payment.branch),
                          selectinload(Payment.registered_by)).order_by(Payment.paid_at))
        if branch_id:
            query = query.where(Payment.branch_id == branch_id)
        if activity_id:
            query = query.where(Member.activity_id == activity_id)
        items = list(db.scalars(query))
        columns = ['Fecha', 'N.º', 'Socio', 'Período', 'Medio', 'Sucursal', 'Importe', 'Estado']
        rows = [[fdatetime(p.paid_at), p.id, f'{p.member.last_name}, {p.member.first_name}', fperiod(p.period),
                 p.method, p.branch.name, money(p.amount), 'Anulado' if p.voided else 'Válido'] for p in items]
        totals = ['Total', '', '', '', '', '', money(sum((p.amount for p in items if not p.voided), Decimal(0))), '']
    elif kind == 'debtors':
        query = select(Member).where(Member.status == MemberStatus.ACTIVE).options(
            selectinload(Member.status_history), selectinload(Member.activity), selectinload(Member.branch))
        if branch_id:
            query = query.where(Member.branch_id == branch_id)
        if activity_id:
            query = query.where(Member.activity_id == activity_id)
        members = list(db.scalars(query.order_by(Member.last_name)))
        paid = paid_periods(db, [m.id for m in members]) if members else {}
        columns = ['Socio', 'DNI', 'Teléfono', 'Actividad', 'Sucursal', 'Meses adeudados', 'Deuda']
        debt_total = Decimal(0)
        for m in members:
            fs = fee_status(m, paid[m.id], until)
            if fs.overdue:
                debt_total += fs.debt
                rows.append([f'{m.last_name}, {m.first_name}', m.dni, m.phone or '', m.activity.name, m.branch.name,
                             ', '.join(fperiod(p) for p in fs.overdue), money(fs.debt)])
        subtitle = f'Al {fdate(until)} · {branch_name}'
        totals = ['Total', f'{len(rows)} socios', '', '', '', '', money(debt_total)]
    elif kind in ('sales', 'transfers'):
        kinds = [MovementKind.SALE] if kind == 'sales' else [MovementKind.TRANSFER_OUT, MovementKind.TRANSFER_IN]
        query = (select(StockMovement).where(in_range(StockMovement.at), StockMovement.kind.in_(kinds))
                 .options(selectinload(StockMovement.product), selectinload(StockMovement.branch),
                          selectinload(StockMovement.user)).order_by(StockMovement.at))
        if branch_id:
            query = query.where(StockMovement.branch_id == branch_id)
        items = list(db.scalars(query))
        if kind == 'sales':
            columns = ['Fecha', 'Comprobante', 'Producto', 'Sucursal', 'Cantidad', 'Precio', 'Descuento', 'Subtotal',
                       'Vendió']
            amount = lambda m: -m.quantity * m.unit_price - (m.discount or 0)  # noqa: E731
            rows = [[fdatetime(m.at), m.reference, m.product.name, m.branch.name, -m.quantity, money(m.unit_price),
                     money(m.discount) if m.discount else '', money(amount(m)), m.user.full_name] for m in items]
            totals = ['Total', '', '', '', sum(-m.quantity for m in items), '',
                      money(sum((m.discount or 0 for m in items), Decimal(0))),
                      money(sum((amount(m) for m in items), Decimal(0))), '']
        else:
            columns = ['Fecha', 'Referencia', 'Producto', 'Sucursal', 'Movimiento', 'Cantidad', 'Responsable']
            rows = [[fdatetime(m.at), m.reference, m.product.name, m.branch.name,
                     'Salida' if m.kind == MovementKind.TRANSFER_OUT else 'Entrada', abs(m.quantity),
                     m.user.full_name] for m in items]
    elif kind == 'purchase_trends':
        query = (select(Member.last_name, Member.first_name, Product.name,
                        func.count(func.distinct(StockMovement.reference)),
                        func.sum(-StockMovement.quantity), func.sum(SALE_AMOUNT))
                 .join(Member, Member.id == StockMovement.member_id).join(Product)
                 .where(in_range(StockMovement.at), StockMovement.kind == MovementKind.SALE)
                 .group_by(Member.last_name, Member.first_name, Product.name)
                 .order_by(func.sum(SALE_AMOUNT).desc()))
        if branch_id:
            query = query.where(StockMovement.branch_id == branch_id)
        columns = ['Socio', 'Producto', 'Compras', 'Unidades', 'Total gastado']
        rows = [[f'{last}, {first}', product, n, units, money(total)]
                for last, first, product, n, units, total in db.execute(query)]
    elif kind == 'classes':
        query = (select(Activity.name, Branch.name, func.count(func.distinct(ClassSession.id)),
                        func.count(func.distinct(ClassSession.id)).filter(ClassSession.status == ClassStatus.CANCELLED),
                        func.count(Enrollment.id), func.count(Enrollment.id).filter(Enrollment.attended.is_(True)))
                 .select_from(ClassSession).join(Activity).join(Branch)
                 .outerjoin(Enrollment, Enrollment.session_id == ClassSession.id)
                 .where(ClassSession.day.between(since, until)).group_by(Activity.name, Branch.name)
                 .order_by(Activity.name, Branch.name))
        if branch_id:
            query = query.where(ClassSession.branch_id == branch_id)
        if activity_id:
            query = query.where(ClassSession.activity_id == activity_id)
        columns = ['Actividad', 'Sucursal', 'Clases', 'Canceladas', 'Inscripciones', 'Presentes', 'Asistencia']
        rows = [[a, b, c, x, e, p, f'{(p / e * 100):.0f} %' if e else '-'] for a, b, c, x, e, p in db.execute(query)]
    elif kind == 'machines':
        query = select(Machine).options(selectinload(Machine.branch)).order_by(Machine.branch_id, Machine.code)
        if branch_id:
            query = query.where(Machine.branch_id == branch_id)
        incidents = Counter(db.scalars(select(Incident.machine_id).where(in_range(Incident.reported_at))))
        costs = dict(db.execute(select(Maintenance.machine_id, func.sum(Maintenance.cost))
                                .where(Maintenance.done_on.between(since, until))
                                .group_by(Maintenance.machine_id)).all())
        status_labels = {'operational': 'Operativa', 'under_repair': 'En reparación',
                         'out_of_service': 'Fuera de servicio'}
        columns = ['Código', 'Equipo', 'Sucursal', 'Estado', 'Garantía hasta', 'Próximo service', 'Incidencias',
                   'Costo mant.']
        rows = [[m.code, f'{m.kind} {m.brand or ""}'.strip(), m.branch.name, status_labels[m.status.value],
                 fdate(m.warranty_until), fdate(m.next_service_on), incidents[m.id],
                 money(costs.get(m.id) or 0)] for m in db.scalars(query)]
    elif kind == 'staff':
        query = select(Employee).options(selectinload(Employee.branch)).where(Employee.is_active.is_(True))
        if branch_id:
            query = query.where(Employee.branch_id == branch_id)
        days = Counter()
        hours = defaultdict(float)
        for w in db.scalars(select(WorkDay).where(WorkDay.day.between(since, until))):
            days[w.employee_id] += 1
            if w.check_out:
                hours[w.employee_id] += (w.check_out.hour * 60 + w.check_out.minute
                                         - w.check_in.hour * 60 - w.check_in.minute) / 60
        classes = Counter(db.scalars(select(ClassSession.teacher_id).where(
            ClassSession.day.between(since, until), ClassSession.status == ClassStatus.DONE)))
        jobs = {'manager': 'Gerencia', 'branch_manager': 'Encargado', 'secretary': 'Secretaría', 'advisor': 'Asesor',
                'teacher': 'Profesor', 'maintenance': 'Mantenimiento'}
        columns = ['Empleado', 'Puesto', 'Sucursal', 'Jornadas', 'Horas', 'Clases dictadas', 'Observaciones']
        rows = [[f'{e.last_name}, {e.first_name}', jobs[e.job.value], e.branch.name, days[e.id],
                 f'{hours[e.id]:.1f}', classes[e.id] if e.job.value == 'teacher' else '-', e.performance_notes or '']
                for e in db.scalars(query.order_by(Employee.last_name))]
    return Report(kind=kind, title=TITLES[kind], subtitle=subtitle, columns=columns, rows=rows, totals=totals,
                  emphasis=emphasis)


@router.get('/history', response_model=list[dict])
def history(db: DB, _: Reader, limit: Annotated[int, Query(le=200)] = 50):
    """RI 8.1.2: reports generated, by whom and with which filters."""
    rows = db.scalars(select(GeneratedReport).order_by(GeneratedReport.at.desc()).limit(limit))
    return [{'id': r.id, 'at': r.at, 'kind': r.kind, 'title': TITLES.get(r.kind, r.kind), 'params': r.params,
             'format': r.format, 'user': r.user.full_name} for r in rows]


@router.get('/{kind}', response_model=Report)
def report(kind: Kind, db: DB, user: Reader, since: date | None = None, until: date | None = None,
           branch_id: int | None = None, activity_id: int | None = None,
           format: Literal['json', 'csv', 'pdf'] = 'json'):
    """RSW 8.1.1–8.1.3: reports filtered by dates, branch and activity, exported to CSV (Excel) or PDF."""
    since, until = _range(since, until)
    branch_id = _branch_scope(user, branch_id)
    result = _build(db, kind, since, until, branch_id, activity_id)
    db.add(GeneratedReport(kind=kind, format=format, user_id=user.id,
                           params={'since': since.isoformat(), 'until': until.isoformat(), 'branch_id': branch_id,
                                   'activity_id': activity_id}))
    db.commit()
    filename = f'{kind}-{since:%Y%m%d}-{until:%Y%m%d}'
    if format == 'csv':
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=';')  # ';' so Excel in Spanish opens it in columns
        writer.writerow(result.columns)
        writer.writerows(result.rows)
        if result.totals:
            writer.writerow(result.totals)
        return Response(buffer.getvalue().encode('utf-8-sig'), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="{filename}.csv"'})
    if format == 'pdf':
        content = pdf.table(result.title, result.subtitle, result.columns, result.rows, totals=result.totals,
                            emphasis=result.emphasis)
        return Response(content, media_type='application/pdf',
                        headers={'Content-Disposition': f'attachment; filename="{filename}.pdf"'})
    return result
