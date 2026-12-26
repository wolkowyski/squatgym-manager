"""The tabular reports (RU8): one function for each, with the same filters. The router exports them to CSV and PDF."""
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from ..models import (Activity, Branch, CheckIn, ClassSession, ClassStatus, Employee, Enrollment, Incident, Machine,
                      Maintenance, Member, MemberStatus, MovementKind, Payment, Product, StockMovement, WorkDay)
from .fees import fee_status, paid_periods
from .formatting import fdate, fdatetime, fperiod, money

# What a sale line earned: quantity times the list price, minus its share of a coupon.
SALE_AMOUNT = -StockMovement.quantity * StockMovement.unit_price - func.coalesce(StockMovement.discount, 0)
CATEGORIES = {'drink': 'Bebidas', 'supplement': 'Suplementos', 'clothing': 'Indumentaria', 'other': 'Otros'}
JOBS = {'manager': 'Gerencia', 'branch_manager': 'Encargado', 'secretary': 'Secretaría', 'advisor': 'Asesor',
        'teacher': 'Profesor', 'maintenance': 'Mantenimiento'}
MACHINE_STATUS = {'operational': 'Operativa', 'under_repair': 'En reparación', 'out_of_service': 'Fuera de servicio'}
WEEKDAYS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']


class Report(BaseModel):
    kind: str = ''
    title: str = ''
    subtitle: str = ''
    columns: list[str]
    rows: list[list]
    totals: list | None = None
    emphasis: list[int] = []  # indexes of subtotal rows (grouped reports), shown in bold


@dataclass
class Filters:
    since: date
    until: date
    branch_id: int | None = None
    activity_id: int | None = None

    def dates(self, moment):
        """Whether a date and time falls in the period."""
        return func.date(moment).between(self.since, self.until)

    def apply(self, query: Select, branch=None, activity=None) -> Select:
        """Adds the branch and the activity, for the reports that have them."""
        if self.branch_id and branch is not None:
            query = query.where(branch == self.branch_id)
        if self.activity_id and activity is not None:
            query = query.where(activity == self.activity_id)
        return query


def total(amounts) -> Decimal:
    return sum(amounts, Decimal(0))


def attendance(db: Session, f: Filters) -> Report:
    query = (select(CheckIn).join(Member).where(f.dates(CheckIn.at))
             .options(selectinload(CheckIn.member).selectinload(Member.activity), selectinload(CheckIn.branch),
                      selectinload(CheckIn.registered_by)).order_by(CheckIn.at))
    items = list(db.scalars(f.apply(query, CheckIn.branch_id, Member.activity_id)))
    return Report(
        columns=['Fecha y hora', 'Socio', 'DNI', 'Actividad', 'Sucursal', 'Resultado', 'Motivo', 'Registró'],
        rows=[[fdatetime(c.at), f'{c.member.last_name}, {c.member.first_name}', c.member.dni, c.member.activity.name,
               c.branch.name, 'Ingresó' if c.allowed else 'Bloqueado', '; '.join(c.reasons), c.registered_by.full_name]
              for c in items],
        totals=['Total', f'{sum(c.allowed for c in items)} ingresos', '', '', '',
                f'{sum(not c.allowed for c in items)} bloqueos', '', ''])


def payments(db: Session, f: Filters) -> Report:
    query = (select(Payment).join(Member).where(f.dates(Payment.paid_at))
             .options(selectinload(Payment.member), selectinload(Payment.branch)).order_by(Payment.paid_at))
    items = list(db.scalars(f.apply(query, Payment.branch_id, Member.activity_id)))
    return Report(
        columns=['Fecha', 'N.º', 'Socio', 'Período', 'Medio', 'Sucursal', 'Importe', 'Estado'],
        rows=[[fdatetime(p.paid_at), p.id, f'{p.member.last_name}, {p.member.first_name}', fperiod(p.period), p.method,
               p.branch.name, money(p.amount), 'Anulado' if p.voided else 'Válido'] for p in items],
        totals=['Total', '', '', '', '', '', money(total(p.amount for p in items if not p.voided)), ''])


def debtors(db: Session, f: Filters) -> Report:
    """Who owes at the end of the period."""
    query = select(Member).where(Member.status == MemberStatus.ACTIVE).options(
        selectinload(Member.status_history), selectinload(Member.activity), selectinload(Member.branch))
    members = list(db.scalars(f.apply(query, Member.branch_id, Member.activity_id).order_by(Member.last_name)))
    paid = paid_periods(db, [m.id for m in members])
    owing = [(m, fees) for m in members if (fees := fee_status(m, paid[m.id], f.until)).overdue]
    return Report(
        columns=['Socio', 'DNI', 'Teléfono', 'Actividad', 'Sucursal', 'Meses adeudados', 'Deuda'],
        rows=[[f'{m.last_name}, {m.first_name}', m.dni, m.phone or '', m.activity.name, m.branch.name,
               ', '.join(fperiod(p) for p in fees.overdue), money(fees.debt)] for m, fees in owing],
        totals=['Total', f'{len(owing)} socios', '', '', '', '', money(total(fees.debt for _, fees in owing))])


def _movements(db: Session, f: Filters, *kinds: MovementKind) -> list[StockMovement]:
    query = (select(StockMovement).where(f.dates(StockMovement.at), StockMovement.kind.in_(kinds))
             .options(selectinload(StockMovement.product), selectinload(StockMovement.branch),
                      selectinload(StockMovement.user)).order_by(StockMovement.at))
    return list(db.scalars(f.apply(query, StockMovement.branch_id)))


def sales(db: Session, f: Filters) -> Report:
    items = _movements(db, f, MovementKind.SALE)
    earned = [-m.quantity * m.unit_price - (m.discount or 0) for m in items]
    return Report(
        columns=['Fecha', 'Comprobante', 'Producto', 'Sucursal', 'Cantidad', 'Precio', 'Descuento', 'Subtotal',
                 'Vendió'],
        rows=[[fdatetime(m.at), m.reference, m.product.name, m.branch.name, -m.quantity, money(m.unit_price),
               money(m.discount) if m.discount else '', money(amount), m.user.full_name]
              for m, amount in zip(items, earned, strict=True)],
        totals=['Total', '', '', '', sum(-m.quantity for m in items), '', money(total(m.discount or 0 for m in items)),
                money(total(earned)), ''])


def transfers(db: Session, f: Filters) -> Report:
    return Report(
        columns=['Fecha', 'Referencia', 'Producto', 'Sucursal', 'Movimiento', 'Cantidad', 'Responsable'],
        rows=[[fdatetime(m.at), m.reference, m.product.name, m.branch.name,
               'Salida' if m.kind == MovementKind.TRANSFER_OUT else 'Entrada', abs(m.quantity), m.user.full_name]
              for m in _movements(db, f, MovementKind.TRANSFER_OUT, MovementKind.TRANSFER_IN)])


def purchase_trends(db: Session, f: Filters) -> Report:
    query = (select(Member.last_name, Member.first_name, Product.name,
                    func.count(func.distinct(StockMovement.reference)),
                    func.sum(-StockMovement.quantity), func.sum(SALE_AMOUNT))
             .join(Member, Member.id == StockMovement.member_id).join(Product)
             .where(f.dates(StockMovement.at), StockMovement.kind == MovementKind.SALE)
             .group_by(Member.id, Product.name).order_by(func.sum(SALE_AMOUNT).desc()))
    return Report(
        columns=['Socio', 'Producto', 'Compras', 'Unidades', 'Total gastado'],
        rows=[[f'{last}, {first}', product, n, units, money(amount)]
              for last, first, product, n, units, amount in db.execute(f.apply(query, StockMovement.branch_id))])


def classes(db: Session, f: Filters) -> Report:
    given = func.count(func.distinct(ClassSession.id))
    query = (select(Activity.name, Branch.name, given, given.filter(ClassSession.status == ClassStatus.CANCELLED),
                    func.count(Enrollment.id), func.count(Enrollment.id).filter(Enrollment.attended.is_(True)))
             .select_from(ClassSession).join(Activity).join(Branch)
             .outerjoin(Enrollment, Enrollment.session_id == ClassSession.id)
             .where(ClassSession.day.between(f.since, f.until)).group_by(Activity.name, Branch.name)
             .order_by(Activity.name, Branch.name))
    data = db.execute(f.apply(query, ClassSession.branch_id, ClassSession.activity_id))
    return Report(columns=['Actividad', 'Sucursal', 'Clases', 'Canceladas', 'Inscripciones', 'Presentes', 'Asistencia'],
                  rows=[[*row, f'{row[5] / row[4] * 100:.0f} %' if row[4] else '-'] for row in data])


def machines(db: Session, f: Filters) -> Report:
    query = select(Machine).options(selectinload(Machine.branch)).order_by(Machine.branch_id, Machine.code)
    incidents = Counter(db.scalars(select(Incident.machine_id).where(f.dates(Incident.reported_at))))
    costs = dict(db.execute(select(Maintenance.machine_id, func.sum(Maintenance.cost))
                            .where(Maintenance.done_on.between(f.since, f.until))
                            .group_by(Maintenance.machine_id)).all())
    return Report(
        columns=['Código', 'Equipo', 'Sucursal', 'Estado', 'Garantía hasta', 'Próximo service', 'Incidencias',
                 'Costo mant.'],
        rows=[[m.code, f'{m.kind} {m.brand or ""}'.strip(), m.branch.name, MACHINE_STATUS[m.status.value],
               fdate(m.warranty_until), fdate(m.next_service_on), incidents[m.id], money(costs.get(m.id) or 0)]
              for m in db.scalars(f.apply(query, Machine.branch_id))])


def staff(db: Session, f: Filters) -> Report:
    query = select(Employee).options(selectinload(Employee.branch)).where(Employee.is_active.is_(True))
    days, minutes = Counter(), Counter()
    for w in db.scalars(select(WorkDay).where(WorkDay.day.between(f.since, f.until))):
        days[w.employee_id] += 1
        if w.check_out:
            minutes[w.employee_id] += (w.check_out.hour - w.check_in.hour) * 60 + w.check_out.minute - w.check_in.minute
    given = Counter(db.scalars(select(ClassSession.teacher_id).where(
        ClassSession.day.between(f.since, f.until), ClassSession.status == ClassStatus.DONE)))
    return Report(
        columns=['Empleado', 'Puesto', 'Sucursal', 'Jornadas', 'Horas', 'Clases dictadas', 'Observaciones'],
        rows=[[f'{e.last_name}, {e.first_name}', JOBS[e.job.value], e.branch.name, days[e.id],
               f'{minutes[e.id] / 60:.1f}', given[e.id] if e.job.value == 'teacher' else '-', e.performance_notes or '']
              for e in db.scalars(f.apply(query, Employee.branch_id).order_by(Employee.last_name))])


def sales_by_branch(db: Session, f: Filters) -> Report:
    """Layout "Cantidad de ventas por sucursal" (TPI 1): branch, then product type, then product, with a total per
    type, per branch and the general total (Warnier diagram)."""
    query = (select(Branch.name, Product.category, Product.name, func.max(StockMovement.unit_price),
                    func.sum(-StockMovement.quantity), func.sum(SALE_AMOUNT))
             .select_from(StockMovement).join(Product).join(Branch)
             .where(f.dates(StockMovement.at), StockMovement.kind == MovementKind.SALE)
             .group_by(Branch.name, Product.category, Product.name)
             .order_by(Branch.name, Product.category, Product.name))
    groups: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for branch, category, *line in db.execute(f.apply(query, StockMovement.branch_id)):
        groups[branch][CATEGORIES.get(category, category)].append(line)

    rows, emphasis = [], []

    def subtotal(*labels: str, lines: list) -> list:
        return [*labels, sum(int(units) for *_, units, _ in lines), money(total(amount for *_, amount in lines))]

    everything = []
    for branch, categories in groups.items():
        for category, lines in categories.items():
            rows += [[branch, category, name, money(price), int(units), money(amount)]
                     for name, price, units, amount in lines]
            emphasis.append(len(rows))
            rows.append(subtotal('', f'Total {category.lower()}', '', '', lines=lines))
        branch_lines = [line for lines in categories.values() for line in lines]
        emphasis.append(len(rows))
        rows.append(subtotal(f'Total {branch}', '', '', '', lines=branch_lines))
        everything += branch_lines
    return Report(columns=['Sucursal', 'Tipo de producto', 'Producto', 'Precio unitario', 'Cantidad vendida', 'Total'],
                  rows=rows, emphasis=emphasis, totals=subtotal('Total general', '', '', '', lines=everything))


def monthly_classes(db: Session, f: Filters) -> Report:
    """Layout "Listado de todas las clases de un mes" (TPI 1): each class with how many days a week it is given, the
    teacher and the students per class."""
    query = (select(ClassSession).options(selectinload(ClassSession.activity), selectinload(ClassSession.branch),
                                          selectinload(ClassSession.teacher), selectinload(ClassSession.enrollments))
             .where(ClassSession.day.between(f.since, f.until), ClassSession.status != ClassStatus.CANCELLED))
    groups: dict[tuple, list[ClassSession]] = defaultdict(list)
    for s in db.scalars(f.apply(query, ClassSession.branch_id, ClassSession.activity_id)):
        groups[(s.activity.name, s.branch.name, s.teacher.full_name if s.teacher else 'Sin profesor')].append(s)
    weeks = max(((f.until - f.since).days + 1) / 7, 1)
    rows = []
    for (activity, branch, teacher), sessions in sorted(groups.items()):
        days = ', '.join(WEEKDAYS[d] for d in sorted({s.day.weekday() for s in sessions}))
        rows.append([activity, branch, round(len(sessions) / weeks) or 1, days, teacher, len(sessions),
                     f'{sum(len(s.enrollments) for s in sessions) / len(sessions):.1f}'])
    return Report(
        columns=['Clase', 'Sucursal', 'Días por semana', 'Días', 'Profesor que dicta', 'Clases', 'Alumnos por clase'],
        rows=rows, totals=['Cantidad de clases', '', '', '', '', sum(r[5] for r in rows), ''])


REPORTS: dict[str, tuple[str, Callable[[Session, Filters], Report]]] = {
    'attendance': ('Asistencia de socios', attendance),
    'payments': ('Pagos de cuotas', payments),
    'debtors': ('Socios con cuota vencida', debtors),
    'sales': ('Ventas del kiosco', sales),
    'purchase_trends': ('Tendencias de compra de socios', purchase_trends),
    'transfers': ('Transferencias de stock entre sucursales', transfers),
    'classes': ('Clases y asistencia por actividad', classes),
    'machines': ('Estado y mantenimiento de equipos', machines),
    'staff': ('Asistencia y desempeño del personal', staff),
    'sales_by_branch': ('Cantidad de ventas por sucursal', sales_by_branch),
    'monthly_classes': ('Clases del período', monthly_classes),
}


def build(db: Session, kind: str, f: Filters, branch_name: str) -> Report:
    title, make = REPORTS[kind]
    period = f'Al {fdate(f.until)}' if kind == 'debtors' else f'Del {fdate(f.since)} al {fdate(f.until)}'
    return make(db, f).model_copy(update={'kind': kind, 'title': title, 'subtitle': f'{period} · {branch_name}'})
