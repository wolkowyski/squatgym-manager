"""Request and response bodies of the API (Pydantic)."""
from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from .models import ClassStatus, MachineStatus, MemberStatus, MovementKind, Role, TaskStatus

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Dni = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^\d{7,8}$')]
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
PaymentMethod = Literal['cash', 'transfer', 'debit', 'credit', 'mercadopago']


def _staff(role: Role) -> Role:
    if role == Role.MEMBER:
        raise ValueError('un socio no es parte del personal')
    return role


Job = Annotated[Role, AfterValidator(_staff)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth / users -----------------------------------------------------------
class Token(BaseModel):
    access_token: str
    token_type: str = 'bearer'


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    role: Role
    branch_id: int | None
    employee_id: int | None
    member_id: int | None = None
    is_active: bool
    must_change_password: bool
    preferences: dict


class Me(UserOut):
    permissions: list[str]
    branch_name: str | None
    phone: str | None = None
    email: str | None = None


class UserCreate(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50,
                                               pattern=r'^[a-z0-9._-]+$')]
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    role: Role
    branch_id: int | None = None
    employee_id: int | None = None
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: Role | None = None
    branch_id: int | None = None
    is_active: bool | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


class Preferences(BaseModel):
    email: bool
    in_app: bool = True


class Profile(BaseModel):
    """What each employee keeps up to date about themself ("Mi perfil", prototype 2026)."""
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = None
    email: EmailStr | None = None


class TemporaryPassword(BaseModel):
    temporary_password: str


# ---- catalog ----------------------------------------------------------------
class BranchOut(ORM):
    id: int
    name: str
    address: str
    phone: str | None


class ActivityOut(ORM):
    id: int
    name: str
    kind: str
    description: str | None
    monthly_fee: Decimal
    picture_id: int | None


class GymActivity(ActivityOut):
    days: list[int]  # of the week, from 0 (Monday), in the next seven days


class GymOut(BaseModel):
    """The cover: what anybody can know about the gym."""
    branches: list[BranchOut]
    activities: list[GymActivity]
    weekly_classes: int


class PictureOut(BaseModel):
    picture_id: int | None


class ActivityIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
    kind: Literal['gym', 'group']
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    monthly_fee: Money


# ---- members ----------------------------------------------------------------
class MemberBase(BaseModel):
    first_name: Name
    last_name: Name
    dni: Dni
    birth_date: date | None = None
    address: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    activity_id: int
    branch_id: int
    medical_certificate_until: date | None = None
    notes: str | None = None


class MemberCreate(MemberBase):
    joined_on: date | None = None


class MemberUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None
    dni: Dni | None = None
    birth_date: date | None = None
    address: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    activity_id: int | None = None
    branch_id: int | None = None
    medical_certificate_until: date | None = None
    notes: str | None = None


class StatusChange(BaseModel):
    status: MemberStatus
    reason: str | None = None


class FeeStatusOut(BaseModel):
    up_to_date: bool
    overdue: list[date]
    pending: list[date]
    due_soon: bool
    next_due: date | None
    debt: Decimal
    paid_until: date | None
    overdue_since: date | None = None
    overdue_fee: Decimal = Decimal('0')


class MonthOut(BaseModel):
    period: date
    state: Literal['paid', 'overdue', 'pending', 'none']


class AccountStateOut(BaseModel):
    """State of the account (2026 design): "Al día" or "Moroso", and whether it allows the entry."""
    name: str
    allows_entry: bool
    days_overdue: int
    grace_days: int
    last_day_allowed: date | None


class AccessOut(BaseModel):
    allowed: bool
    blocks: list[str]
    warnings: list[str]


class MemberOut(ORM):
    id: int
    first_name: str
    last_name: str
    dni: str
    birth_date: date | None
    address: str | None
    phone: str | None
    email: str | None
    activity: ActivityOut
    branch: BranchOut
    joined_on: date
    status: MemberStatus
    medical_certificate_until: date | None
    notes: str | None


class MemberListItem(BaseModel):
    id: int
    first_name: str
    last_name: str
    dni: str
    activity: str
    branch: str
    status: MemberStatus
    fee_up_to_date: bool
    debt: Decimal
    account_state: str
    medical_certificate_until: date | None
    access: AccessOut
    last_visit: date | None = None


class StatusHistoryOut(ORM):
    status: MemberStatus
    at: date
    reason: str | None


class DocumentOut(ORM):
    id: int
    kind: str
    filename: str
    content_type: str
    size: int
    uploaded_at: datetime


class HealthDeclarationOut(BaseModel):
    """Declaración jurada de salud (2026 design)."""
    id: int
    submitted_at: datetime
    valid_until: date
    expired: bool
    answers: dict[str, bool]
    flagged: list[str]  # the questions answered yes, as text
    details: str | None
    emergency_contact: str
    emergency_phone: str
    signature: str


class MemberDetail(BaseModel):
    member: MemberOut
    fees: FeeStatusOut
    account_state: AccountStateOut
    months: list[MonthOut]
    access: AccessOut
    portal_username: str | None = None
    health_declaration: HealthDeclarationOut | None = None
    status_history: list[StatusHistoryOut]
    documents: list[DocumentOut]


class Page[T](BaseModel):
    items: list[T]
    total: int


# ---- payments ---------------------------------------------------------------
class PaymentCreate(BaseModel):
    member_id: int
    period: date  # any day of the paid month
    amount: Money | None = None  # defaults to the activity's monthly fee
    method: PaymentMethod
    branch_id: int


class PaymentVoid(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]


class PaymentOut(ORM):
    id: int
    member_id: int
    member_name: str
    period: date
    amount: Decimal
    method: str
    paid_at: datetime
    branch: str
    registered_by: str
    voided: bool
    void_reason: str | None
    transaction_id: str | None = None
    authorization_code: str | None = None
    card_last4: str | None = None


class AccountStatement(BaseModel):
    member_id: int
    member_name: str
    monthly_fee: Decimal
    fees: FeeStatusOut
    account_state: AccountStateOut
    payments: list[PaymentOut]


# ---- member portal (CU "Realizar Pago", 2026 design) -------------------------
class PortalAccount(BaseModel):
    """CU "Consultar Estado de Cuenta": activities, amount to pay, due date and state. With the ID and the entry, the
    portal draws the card that the member shows at the front desk."""
    member_id: int
    member_name: str
    dni: str
    joined_on: date
    access: AccessOut
    months: list[MonthOut]
    activity: str
    monthly_fee: Decimal
    branch: str
    fees: FeeStatusOut
    account_state: AccountStateOut
    amount_due: Decimal
    payments: list[PaymentOut]


class CardIn(BaseModel):
    # Plain strings on purpose: the app validates them itself (step 10 of the use case) and
    # never echoes the card number back in a validation error.
    number: str = ''
    holder: str = ''
    expiry: str = ''  # MM/AA
    cvv: str = ''


class PortalPaymentIn(BaseModel):
    method: Literal['debit', 'credit']
    card: CardIn


class PortalPaymentResult(BaseModel):
    transaction_id: str
    authorization_code: str
    amount: Decimal
    card_last4: str
    payments: list[PaymentOut]
    account_state: AccountStateOut


class PortalAccess(BaseModel):
    username: str
    temporary_password: str


class PortalPlan(BaseModel):
    """CU "Consultar Plan Contratado"."""
    member_name: str
    activity: ActivityOut
    branch: BranchOut
    joined_on: date
    paid_until: date | None
    next_due: date | None
    medical_certificate_until: date | None
    health_declaration_until: date | None
    classes_per_week: int  # scheduled classes of the activity in the branch, this week


class PortalClass(BaseModel):
    """A class of the member's activity and branch (CU "Consultar Cronograma de Clases")."""
    id: int
    activity: str
    day: date
    start_time: time
    end_time: time
    room: str
    teacher_name: str | None
    capacity: int
    enrolled: int
    status: ClassStatus
    cancel_reason: str | None
    i_am_enrolled: bool
    can_enroll: bool  # there is a place, it has not started and the account allows the entry
    plan_name: str | None = None


class PortalVisit(BaseModel):
    at: datetime
    branch: str
    allowed: bool
    reasons: list[str]
    class_name: str | None = None


class PortalClassAttendance(BaseModel):
    day: date
    start_time: time
    activity: str
    attended: bool | None  # None: the teacher has not taken attendance yet


class PortalAttendance(BaseModel):
    """CU "Consultar Historial de Asistencia"."""
    visits: list[PortalVisit]
    classes: list[PortalClassAttendance]
    visits_this_month: int
    classes_attended: int
    classes_missed: int


class HealthQuestion(BaseModel):
    key: str
    text: str


class HealthForm(BaseModel):
    questions: list[HealthQuestion]
    current: HealthDeclarationOut | None


class HealthDeclarationIn(BaseModel):
    answers: dict[str, bool]
    details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    emergency_contact: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    emergency_phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^[\d\s+()-]{6,30}$')]
    signature: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    accepted: bool


# ---- check-ins --------------------------------------------------------------
class CheckInCreate(BaseModel):
    dni: Dni | None = None
    member_id: int | None = None
    branch_id: int
    class_session_id: int | None = None


class CheckInOut(BaseModel):
    id: int
    at: datetime
    member_id: int
    member_name: str
    dni: str
    activity: str
    branch: str
    allowed: bool
    reasons: list[str]
    warnings: list[str] = []
    registered_by: str
    class_session_id: int | None = None


# ---- classes ----------------------------------------------------------------
class ClassCreate(BaseModel):
    activity_id: int
    branch_id: int
    teacher_id: int | None = None
    room: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    day: date
    start_time: time
    end_time: time
    capacity: Annotated[int, Field(gt=0, le=200)]
    repeat_weeks: Annotated[int, Field(ge=1, le=12)] = 1


class ClassUpdate(BaseModel):
    teacher_id: int | None = None
    room: str | None = None
    day: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    capacity: Annotated[int, Field(gt=0, le=200)] | None = None


class ClassCancel(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]


class EnrollmentOut(BaseModel):
    id: int
    member_id: int
    member_name: str
    dni: str
    attended: bool | None


class ClassOut(BaseModel):
    id: int
    activity: ActivityOut
    branch: BranchOut
    teacher_id: int | None
    teacher_name: str | None
    room: str
    day: date
    start_time: time
    end_time: time
    capacity: int
    enrolled: int
    status: ClassStatus
    cancel_reason: str | None
    plan_id: int | None = None
    plan_name: str | None = None


class ClassDetail(ClassOut):
    enrollments: list[EnrollmentOut]


class AttendanceMark(BaseModel):
    member_id: int
    attended: bool


# ---- staff ------------------------------------------------------------------
class ShiftIn(BaseModel):
    branch_id: int
    weekday: Annotated[int, Field(ge=0, le=6)]
    start_time: time
    end_time: time


class ShiftOut(ORM):
    id: int
    branch_id: int
    weekday: int
    start_time: time
    end_time: time


class EmployeeBase(BaseModel):
    first_name: Name
    last_name: Name
    dni: Dni
    job: Job
    branch_id: int
    phone: str | None = None
    email: EmailStr | None = None
    performance_notes: str | None = None


class EmployeeUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None
    job: Job | None = None
    branch_id: int | None = None
    phone: str | None = None
    email: EmailStr | None = None
    is_active: bool | None = None
    performance_notes: str | None = None


class EmployeeOut(ORM):
    id: int
    first_name: str
    last_name: str
    full_name: str
    dni: str
    job: Role
    branch: BranchOut
    phone: str | None
    email: str | None
    is_active: bool
    performance_notes: str | None
    shifts: list[ShiftOut]


class WorkDayIn(BaseModel):
    employee_id: int
    branch_id: int
    day: date
    check_in: time
    check_out: time | None = None
    notes: str | None = None


class WorkDayOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    branch: str
    day: date
    check_in: time
    check_out: time | None
    hours: float | None
    notes: str | None
    confirmed_at: datetime | None = None
    confirmed_by: str | None = None


class WorkDayUpdate(BaseModel):
    """Correction of a work day by the branch manager (2026 design, requisito 3.1.7b)."""
    check_in: time | None = None
    check_out: time | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class TaskIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    description: str | None = None
    assigned_to_id: int
    branch_id: int
    due_on: date | None = None


class TaskUpdate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)] | None = None
    description: str | None = None
    due_on: date | None = None


class TaskSupervise(BaseModel):
    note: str | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None
    branch: str
    assigned_to_id: int
    assigned_to: str
    created_by_id: int
    created_by: str
    due_on: date | None
    status: TaskStatus
    done_at: datetime | None
    supervised_by: str | None
    supervised_at: datetime | None
    supervision_note: str | None


# ---- stock ------------------------------------------------------------------
class ProductIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    category: Literal['drink', 'clothing', 'supplement', 'other']
    description: str | None = None
    price: Money
    min_stock: Annotated[int, Field(ge=0)] = 5
    perishable: bool = False


class ProductUpdate(BaseModel):
    name: str | None = None
    category: Literal['drink', 'clothing', 'supplement', 'other'] | None = None
    description: str | None = None
    price: Money | None = None
    min_stock: Annotated[int, Field(ge=0)] | None = None
    perishable: bool | None = None


class StockRow(BaseModel):
    product_id: int
    product: str
    picture_id: int | None
    category: str
    price: Decimal
    min_stock: int
    branch_id: int
    branch: str
    quantity: int
    expires_on: date | None
    low: bool
    expiring: bool


class SaleItem(BaseModel):
    product_id: int
    quantity: Annotated[int, Field(gt=0)]


class SaleIn(BaseModel):
    branch_id: int
    member_id: int | None = None
    items: Annotated[list[SaleItem], Field(min_length=1)]
    coupon_code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=30)] | None = None
    method: Literal['cash', 'card', 'qr', 'transfer'] = 'cash'


class CountIn(BaseModel):
    """The units somebody counted on the shelf, to fix the ones of the system."""
    branch_id: int
    product_id: int
    counted: Annotated[int, Field(ge=0, le=100_000)]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class CountOut(BaseModel):
    product: str
    quantity: int
    difference: int  # what was missing (negative) or left over


class SaleRow(BaseModel):
    reference: str
    at: datetime
    branch: str
    products: str
    units: int
    member_name: str | None
    user: str
    method: str | None  # the sales of before this was recorded have none
    total: Decimal


class SalesHistory(BaseModel):
    count: int
    total: Decimal
    by_method: dict[str, Decimal]
    items: list[SaleRow]


class PurchaseIn(BaseModel):
    branch_id: int
    product_id: int
    quantity: Annotated[int, Field(gt=0)]
    expires_on: date | None = None


class TransferIn(BaseModel):
    product_id: int
    from_branch_id: int
    to_branch_id: int
    quantity: Annotated[int, Field(gt=0)]


class MovementOut(BaseModel):
    id: int
    at: datetime
    kind: MovementKind
    product: str
    branch: str
    quantity: int
    unit_price: Decimal | None
    member_name: str | None
    reference: str | None
    user: str
    discount: Decimal | None = None
    method: str | None = None


class SaleOut(BaseModel):
    reference: str
    subtotal: Decimal
    discount: Decimal = Decimal('0')
    coupon_code: str | None = None
    total: Decimal
    movements: list[MovementOut]


# ---- coupons (TPI 1 2026) -------------------------------------------------------
class CouponIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r'^[A-Za-z0-9-]{4,30}$')]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    kind: Literal['percent', 'amount']
    value: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
    valid_from: date
    valid_until: date
    branch_id: int | None = None
    max_uses: Annotated[int, Field(gt=0)] | None = None


class CouponUpdate(BaseModel):
    active: bool | None = None
    valid_until: date | None = None
    max_uses: Annotated[int, Field(gt=0)] | None = None


class CouponOut(BaseModel):
    id: int
    code: str
    description: str
    kind: str
    value: Decimal
    valid_from: date
    valid_until: date
    branch: str | None
    max_uses: int | None
    uses: int
    discounted: Decimal
    active: bool
    status: str  # vigente, programado, vencido, agotado, inactivo


class CouponCheck(BaseModel):
    code: str
    description: str
    discount: Decimal
    total: Decimal


# ---- machines ---------------------------------------------------------------
class MachineIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20)]
    kind: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    brand: str | None = None
    model: str | None = None
    branch_id: int
    location: str | None = None
    purchased_on: date | None = None
    warranty_until: date | None = None
    next_service_on: date | None = None
    technical_notes: str | None = None


class MachineUpdate(BaseModel):
    kind: str | None = None
    brand: str | None = None
    model: str | None = None
    branch_id: int | None = None
    location: str | None = None
    warranty_until: date | None = None
    next_service_on: date | None = None
    status: MachineStatus | None = None
    technical_notes: str | None = None


class MachineOut(ORM):
    id: int
    code: str
    kind: str
    brand: str | None
    model: str | None
    branch: BranchOut
    location: str | None
    purchased_on: date | None
    warranty_until: date | None
    next_service_on: date | None
    status: MachineStatus
    technical_notes: str | None
    open_incidents: int = 0


class IncidentIn(BaseModel):
    machine_id: int
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3)]
    out_of_service: bool = False


class IncidentResolve(BaseModel):
    resolution: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3)]


class IncidentOut(BaseModel):
    id: int
    machine_id: int
    machine: str
    branch: str
    reported_at: datetime
    reported_by: str
    description: str
    resolved: bool
    resolved_at: datetime | None
    resolution: str | None


class MaintenanceIn(BaseModel):
    machine_id: int
    done_on: date
    kind: Literal['preventive', 'corrective']
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3)]
    cost: Annotated[Decimal, Field(ge=0)] | None = None
    done_by: str | None = None
    next_service_on: date | None = None


class MaintenanceOut(ORM):
    id: int
    machine_id: int
    done_on: date
    kind: str
    description: str
    cost: Decimal | None
    done_by: str | None


class MachineDetail(BaseModel):
    machine: MachineOut
    incidents: list[IncidentOut]
    maintenances: list[MaintenanceOut]


# ---- notifications and messages --------------------------------------------
class NotificationOut(BaseModel):
    id: int
    created_at: datetime
    kind: str
    title: str
    body: str | None
    link: str | None
    read: bool


class MessageIn(BaseModel):
    channel: Literal['whatsapp', 'email', 'system']
    audience: Literal['members:all', 'members:branch', 'members:overdue', 'staff:all', 'staff:teacher',
                      'staff:advisor', 'member']
    branch_id: int | None = None
    member_id: int | None = None
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3)]


class MessageOut(BaseModel):
    id: int
    created_at: datetime
    channel: str
    audience: str
    subject: str
    body: str
    recipients: list[dict]
    sent_by: str | None
    status: str


# ---- audit ------------------------------------------------------------------
class AuditOut(BaseModel):
    id: int
    at: datetime
    user: str | None
    action: str
    entity: str
    entity_id: int | None
    detail: dict | None


# ---- branch manager (2026 design, actor Encargado) ----------------------------
class RestockSuggestion(BaseModel):
    product_id: int
    product: str
    category: str
    quantity: int
    min_stock: int
    suggested: int


class RestockItemIn(BaseModel):
    product_id: int
    quantity: Annotated[int, Field(gt=0, le=10000)]


class RestockOrderIn(BaseModel):
    branch_id: int
    supplier: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    items: Annotated[list[RestockItemIn], Field(min_length=1)]


class RestockItemOut(BaseModel):
    product_id: int
    product: str
    quantity: int


class RestockOrderOut(BaseModel):
    id: int
    branch_id: int
    branch: str
    supplier: str | None
    notes: str | None
    status: str
    created_at: datetime
    created_by: str
    closed_at: datetime | None
    closed_by: str | None
    items: list[RestockItemOut]
    units: int


class LogbookIn(BaseModel):
    branch_id: int
    kind: Literal['absence', 'incident', 'shift_change', 'other']
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
    employee_id: int | None = None
    class_session_id: int | None = None


class LogbookOut(BaseModel):
    id: int
    at: datetime
    branch: str
    kind: str
    description: str
    employee_name: str | None
    class_label: str | None
    created_by: str


# ---- class planning (prototype 2026) -----------------------------------------------
Intensity = Literal['low', 'medium', 'high']


class ExerciseIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
    duration_min: Annotated[int, Field(ge=1, le=120)]
    sets: Annotated[int, Field(ge=1, le=20)]
    intensity: Intensity


class ExerciseUpdate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)] | None = None
    duration_min: Annotated[int, Field(ge=1, le=120)] | None = None
    sets: Annotated[int, Field(ge=1, le=20)] | None = None
    intensity: Intensity | None = None
    active: bool | None = None


class ExerciseOut(ORM):
    id: int
    name: str
    duration_min: int
    sets: int
    intensity: str
    active: bool


class PlanItemIn(BaseModel):
    exercise_id: int
    duration_min: Annotated[int, Field(ge=1, le=120)]
    sets: Annotated[int, Field(ge=1, le=20)]
    intensity: Intensity


class PlanIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=100)]
    items: Annotated[list[PlanItemIn], Field(min_length=1, max_length=40)]
    teacher_id: int | None = None  # managers can plan for a teacher; a teacher plans for themself


class PlanItemOut(BaseModel):
    position: int
    exercise_id: int
    exercise: str
    duration_min: int
    sets: int
    intensity: str


class PlanOut(BaseModel):
    id: int
    name: str
    teacher_id: int
    teacher_name: str
    updated_at: datetime
    items: list[PlanItemOut]
    total_minutes: int
    upcoming_classes: int


class ClassPlanAssign(BaseModel):
    plan_id: int | None
