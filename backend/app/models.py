"""ORM models. Each block notes the ERS requirement (RU/RI) it stores.

Identifiers are in English; the user interface and messages are in Spanish.
"""
import enum
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (JSON, Boolean, Date, DateTime, Enum, ForeignKey, Index, Integer, LargeBinary, Numeric, String,
                        Text, Time, UniqueConstraint, func, text)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _enum(cls):
    # Stored as VARCHAR with a CHECK constraint: easier to migrate than native PG enums.
    return Enum(cls, native_enum=False, length=30, values_callable=lambda e: [m.value for m in e])


class Role(str, enum.Enum):
    MANAGER = 'manager'                # Gerencia / propietarios
    BRANCH_MANAGER = 'branch_manager'  # Encargado de sucursal
    SECRETARY = 'secretary'            # Secretaria / kiosco
    ADVISOR = 'advisor'                # Asesor de turno (sala de musculación)
    TEACHER = 'teacher'                # Profesor
    MAINTENANCE = 'maintenance'        # Personal de mantenimiento
    MEMBER = 'member'                  # Socio (actor Alumno del diseño 2026): portal de autogestión


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Branches, users and audit (RU10, RNF 1.5, RNF 1.6)
# --------------------------------------------------------------------------

class Branch(Base):
    __tablename__ = 'branches'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    address: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30))


class User(Timestamped, Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role))
    branch_id: Mapped[int | None] = mapped_column(ForeignKey('branches.id'))
    employee_id: Mapped[int | None] = mapped_column(ForeignKey('employees.id'), unique=True)
    # Only for the "member" role: the member this portal account belongs to.
    member_id: Mapped[int | None] = mapped_column(ForeignKey('members.id'), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    # RU11 / RSW 9.1.4: which channels the user wants for notifications.
    preferences: Mapped[dict] = mapped_column(JSON, default=lambda: {'email': False, 'in_app': True})

    branch: Mapped[Branch | None] = relationship()
    employee: Mapped[Employee | None] = relationship(back_populates='user')
    member: Mapped[Member | None] = relationship()


class AuditLog(Base):
    """RNF 1.5: who did what, when, and what changed."""
    __tablename__ = 'audit_log'
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    action: Mapped[str] = mapped_column(String(30))       # create, update, delete, cancel, login, search...
    entity: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, index=True)
    detail: Mapped[dict | None] = mapped_column(JSON)

    user: Mapped[User | None] = relationship()


# --------------------------------------------------------------------------
# Members and documents (RU1)
# --------------------------------------------------------------------------

class Picture(Base):
    """A photo of an activity or of a product (prototype 2026), kept in the database like the documents."""
    __tablename__ = 'pictures'
    id: Mapped[int] = mapped_column(primary_key=True)
    content_type: Mapped[str] = mapped_column(String(30))
    content: Mapped[bytes] = mapped_column(LargeBinary)


class Activity(Base):
    """An activity offered by the gym (musculación, zumba, ...) and its monthly fee."""
    __tablename__ = 'activities'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    kind: Mapped[str] = mapped_column(String(20))  # 'gym' (sala) or 'group' (clase grupal)
    description: Mapped[str | None] = mapped_column(Text)
    monthly_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    picture_id: Mapped[int | None] = mapped_column(ForeignKey('pictures.id'))


class MemberStatus(str, enum.Enum):
    ACTIVE = 'active'
    INACTIVE = 'inactive'  # baja


class Member(Timestamped, Base):
    """RI 1.1.1: socio."""
    __tablename__ = 'members'
    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60), index=True)
    dni: Mapped[str] = mapped_column(String(12), unique=True)
    birth_date: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(120))
    activity_id: Mapped[int] = mapped_column(ForeignKey('activities.id'))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    joined_on: Mapped[date] = mapped_column(Date)
    status: Mapped[MemberStatus] = mapped_column(_enum(MemberStatus), default=MemberStatus.ACTIVE)
    medical_certificate_until: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)

    activity: Mapped[Activity] = relationship()
    branch: Mapped[Branch] = relationship()
    status_history: Mapped[list[MemberStatusChange]] = relationship(
        back_populates='member', order_by='MemberStatusChange.at')


class MemberStatusChange(Base):
    """RI 1.1.1: historial de inscripciones y bajas."""
    __tablename__ = 'member_status_changes'
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id', ondelete='CASCADE'), index=True)
    status: Mapped[MemberStatus] = mapped_column(_enum(MemberStatus))
    at: Mapped[date] = mapped_column(Date)
    reason: Mapped[str | None] = mapped_column(String(200))
    member: Mapped[Member] = relationship(back_populates='status_history')


class MemberDocument(Base):
    """RSW 1.1.6: certificados y autorizaciones adjuntos (stored in the database)."""
    __tablename__ = 'member_documents'
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id', ondelete='CASCADE'), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # certificate, authorization, other
    filename: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))


class HealthDeclaration(Base):
    """Declaración jurada de salud (2026 design, actor Alumno): the member answers it in the
    portal. Each submission is kept; the latest one counts and lasts a year."""
    __tablename__ = 'health_declarations'
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id', ondelete='CASCADE'), index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    answers: Mapped[dict] = mapped_column(JSON, default=dict)  # question key -> yes/no
    details: Mapped[str | None] = mapped_column(Text)  # required when some answer is yes
    emergency_contact: Mapped[str] = mapped_column(String(120))
    emergency_phone: Mapped[str] = mapped_column(String(30))
    signature: Mapped[str] = mapped_column(String(120))  # full name typed by the member
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    member: Mapped[Member] = relationship()


# --------------------------------------------------------------------------
# Payments (RU3)
# --------------------------------------------------------------------------

class Payment(Base):
    """RI 3.1.1: one payment covers one monthly period of a member."""
    __tablename__ = 'payments'
    # A period can be paid once; a voided payment frees it (also protects against double submits).
    __table_args__ = (Index('uq_payment_member_period', 'member_id', 'period', unique=True,
                            postgresql_where=text('NOT voided')),)
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id'), index=True)
    period: Mapped[date] = mapped_column(Date, index=True)  # first day of the paid month
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    method: Mapped[str] = mapped_column(String(20))  # cash, transfer, debit, credit, mercadopago
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    registered_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    # RSW 3.1.4: corrections keep the original row; a voided payment no longer counts.
    voided: Mapped[bool] = mapped_column(Boolean, default=False)
    void_reason: Mapped[str | None] = mapped_column(String(200))
    # Online payments (CU "Realizar Pago", 2026 design): data returned by the financial entity.
    # Only the last four digits of the card are kept, never the full number.
    transaction_id: Mapped[str | None] = mapped_column(String(40), index=True)
    authorization_code: Mapped[str | None] = mapped_column(String(20))
    card_last4: Mapped[str | None] = mapped_column(String(4))

    member: Mapped[Member] = relationship()
    branch: Mapped[Branch] = relationship()
    registered_by: Mapped[User] = relationship()


# --------------------------------------------------------------------------
# Attendance (RU2, RU15) and classes (RU4, RU14)
# --------------------------------------------------------------------------

class CheckIn(Base):
    """RI 2.1.1: every entry attempt, allowed or blocked."""
    __tablename__ = 'check_ins'
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id'), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    class_session_id: Mapped[int | None] = mapped_column(ForeignKey('class_sessions.id'))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    allowed: Mapped[bool] = mapped_column(Boolean)
    reasons: Mapped[list] = mapped_column(JSON, default=list)  # why it was blocked or warned
    registered_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))

    member: Mapped[Member] = relationship()
    branch: Mapped[Branch] = relationship()
    registered_by: Mapped[User] = relationship()


class ClassStatus(str, enum.Enum):
    SCHEDULED = 'scheduled'
    CANCELLED = 'cancelled'
    DONE = 'done'


class ClassSession(Base):
    """RI 4.1.1: one class on a given date (the weekly schedule is generated as sessions)."""
    __tablename__ = 'class_sessions'
    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey('activities.id'))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey('employees.id'))
    room: Mapped[str] = mapped_column(String(40))
    day: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[ClassStatus] = mapped_column(_enum(ClassStatus), default=ClassStatus.SCHEDULED)
    cancel_reason: Mapped[str | None] = mapped_column(String(200))
    # Prototype 2026: the teacher assigns one of their class plans to the class.
    plan_id: Mapped[int | None] = mapped_column(ForeignKey('class_plans.id', ondelete='SET NULL'))

    activity: Mapped[Activity] = relationship()
    branch: Mapped[Branch] = relationship()
    teacher: Mapped[Employee | None] = relationship()
    plan: Mapped[ClassPlan | None] = relationship()
    enrollments: Mapped[list[Enrollment]] = relationship(back_populates='session', cascade='all, delete-orphan')


class Enrollment(Base):
    """Lista de inscriptos de una clase (RI 4.1.1)."""
    __tablename__ = 'enrollments'
    __table_args__ = (UniqueConstraint('session_id', 'member_id'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey('class_sessions.id', ondelete='CASCADE'), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey('members.id'))
    attended: Mapped[bool | None] = mapped_column(Boolean)  # None until the teacher takes attendance
    session: Mapped[ClassSession] = relationship(back_populates='enrollments')
    member: Mapped[Member] = relationship()


# --------------------------------------------------------------------------
# Staff, shifts, work days and supervised tasks (RU5, RU10)
# --------------------------------------------------------------------------

class Employee(Timestamped, Base):
    """RI 5.1.1."""
    __tablename__ = 'employees'
    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    dni: Mapped[str] = mapped_column(String(12), unique=True)
    job: Mapped[Role] = mapped_column(_enum(Role))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    performance_notes: Mapped[str | None] = mapped_column(Text)

    branch: Mapped[Branch] = relationship()
    user: Mapped[User | None] = relationship(back_populates='employee')
    shifts: Mapped[list[Shift]] = relationship(back_populates='employee', cascade='all, delete-orphan')

    @property
    def full_name(self) -> str:
        return f'{self.first_name} {self.last_name}'


class Shift(Base):
    """Weekly shift of an employee (RI 5.1.1 horarios y turnos)."""
    __tablename__ = 'shifts'
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id', ondelete='CASCADE'), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    employee: Mapped[Employee] = relationship(back_populates='shifts')
    branch: Mapped[Branch] = relationship()


class WorkDay(Base):
    """RSW 5.1.5: jornadas trabajadas (attendance of the staff)."""
    __tablename__ = 'work_days'
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    day: Mapped[date] = mapped_column(Date, index=True)
    check_in: Mapped[time] = mapped_column(Time)
    check_out: Mapped[time | None] = mapped_column(Time)
    registered_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    notes: Mapped[str | None] = mapped_column(String(200))
    # 2026 design, CU "Controlar Asistencia de Profesores" (requisito 3.1.7): the branch
    # manager confirms the record or corrects it (the correction is audited).
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    employee: Mapped[Employee] = relationship()
    branch: Mapped[Branch] = relationship()
    confirmed_by: Mapped[User | None] = relationship(foreign_keys=[confirmed_by_id])


class TaskStatus(str, enum.Enum):
    PENDING = 'pending'
    DONE = 'done'
    SUPERVISED = 'supervised'


class Task(Base):
    """RSW 10.1.3: tasks assigned by a branch manager and the record of their supervision."""
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    assigned_to_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    due_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[TaskStatus] = mapped_column(_enum(TaskStatus), default=TaskStatus.PENDING)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    supervised_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    supervised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    supervision_note: Mapped[str | None] = mapped_column(String(300))

    branch: Mapped[Branch] = relationship()
    assigned_to: Mapped[User] = relationship(foreign_keys=[assigned_to_id])
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    supervised_by: Mapped[User | None] = relationship(foreign_keys=[supervised_by_id])


# --------------------------------------------------------------------------
# Products and stock (RU6)
# --------------------------------------------------------------------------

class Product(Base):
    """RI 6.1.1."""
    __tablename__ = 'products'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    category: Mapped[str] = mapped_column(String(30))  # drink, clothing, supplement
    description: Mapped[str | None] = mapped_column(String(200))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    min_stock: Mapped[int] = mapped_column(Integer, default=5)
    perishable: Mapped[bool] = mapped_column(Boolean, default=False)
    picture_id: Mapped[int | None] = mapped_column(ForeignKey('pictures.id'))


class Stock(Base):
    """Units of a product in a branch, with the nearest expiration date."""
    __tablename__ = 'stock'
    __table_args__ = (UniqueConstraint('product_id', 'branch_id'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey('products.id'))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    expires_on: Mapped[date | None] = mapped_column(Date)
    product: Mapped[Product] = relationship()
    branch: Mapped[Branch] = relationship()


class MovementKind(str, enum.Enum):
    PURCHASE = 'purchase'          # ingreso de mercadería
    SALE = 'sale'                  # venta interna
    TRANSFER_OUT = 'transfer_out'
    TRANSFER_IN = 'transfer_in'
    ADJUSTMENT = 'adjustment'


class Coupon(Base):
    """Cupón de descuento del kiosco (TPI 1 y prototipo de 2026: "Cupones", "aplicar promociones").
    A percentage or a fixed amount, valid between two dates, for one branch or both, with an
    optional limit of uses."""
    __tablename__ = 'coupons'
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    description: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(10))  # percent, amount
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date] = mapped_column(Date)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey('branches.id'))  # None: both branches
    max_uses: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    branch: Mapped[Branch | None] = relationship()


class StockMovement(Base):
    """RI 6.1.2: every change of stock."""
    __tablename__ = 'stock_movements'
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kind: Mapped[MovementKind] = mapped_column(_enum(MovementKind))
    product_id: Mapped[int] = mapped_column(ForeignKey('products.id'), index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'), index=True)
    quantity: Mapped[int] = mapped_column(Integer)  # signed: negative when stock goes out
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    member_id: Mapped[int | None] = mapped_column(ForeignKey('members.id'))  # buyer, for purchase trends
    reference: Mapped[str | None] = mapped_column(String(60))  # groups a sale or a transfer
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    # Coupon of the sale (TPI 1 2026): the discount is split among the lines of the sale, so
    # what a line earned is quantity * unit_price - discount.
    coupon_id: Mapped[int | None] = mapped_column(ForeignKey('coupons.id'), index=True)
    discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    method: Mapped[str | None] = mapped_column(String(20))  # how the sale was paid: cash, card, qr, transfer
    product: Mapped[Product] = relationship()
    branch: Mapped[Branch] = relationship()
    member: Mapped[Member | None] = relationship()
    user: Mapped[User] = relationship()


# --------------------------------------------------------------------------
# Machines, incidents and maintenance (RU7, RU15)
# --------------------------------------------------------------------------

class MachineStatus(str, enum.Enum):
    OPERATIONAL = 'operational'
    UNDER_REPAIR = 'under_repair'
    OUT_OF_SERVICE = 'out_of_service'


class Machine(Base):
    """RI 7.1.1."""
    __tablename__ = 'machines'
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    kind: Mapped[str] = mapped_column(String(60))
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'))
    location: Mapped[str | None] = mapped_column(String(60))
    purchased_on: Mapped[date | None] = mapped_column(Date)
    warranty_until: Mapped[date | None] = mapped_column(Date)
    next_service_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[MachineStatus] = mapped_column(_enum(MachineStatus), default=MachineStatus.OPERATIONAL)
    technical_notes: Mapped[str | None] = mapped_column(Text)
    branch: Mapped[Branch] = relationship()


class Incident(Base):
    """RI 7.1.2 / RI 15.1.3."""
    __tablename__ = 'incidents'
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey('machines.id'), index=True)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reported_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    description: Mapped[str] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution: Mapped[str | None] = mapped_column(Text)
    machine: Mapped[Machine] = relationship()
    reported_by: Mapped[User] = relationship()


class Maintenance(Base):
    """RI 7.1.2: service and repairs."""
    __tablename__ = 'maintenances'
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey('machines.id'), index=True)
    done_on: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(20))  # preventive, corrective
    description: Mapped[str] = mapped_column(Text)
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    done_by: Mapped[str | None] = mapped_column(String(120))
    registered_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    machine: Mapped[Machine] = relationship()


# --------------------------------------------------------------------------
# Notifications, messages and reports (RU8, RU9, RU11, RU13)
# --------------------------------------------------------------------------

class Notification(Base):
    """RI 11.1.1: automatic alerts and event notices, shown in the app."""
    __tablename__ = 'notifications'
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    kind: Mapped[str] = mapped_column(String(40))  # fee_due, certificate, low_stock, warranty, class_cancelled...
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(120))  # route in the web app
    branch_id: Mapped[int | None] = mapped_column(ForeignKey('branches.id'))
    # Who sees it: a role (and optionally a branch) or a single user.
    roles: Mapped[list] = mapped_column(JSON, default=list)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    # Automatic alerts are deduplicated by this key (e.g. 'low_stock:3:1:2026-11-30').
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    read_by: Mapped[list] = mapped_column(JSON, default=list)  # user ids
    emailed: Mapped[bool] = mapped_column(Boolean, default=False)


class Message(Base):
    """RI 9.1.1: messages sent to members or staff. WhatsApp and e-mail are simulated (outbox)."""
    __tablename__ = 'messages'
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    channel: Mapped[str] = mapped_column(String(20))  # whatsapp, email, system
    audience: Mapped[str] = mapped_column(String(60))  # e.g. 'members:all', 'members:branch:1', 'staff:teacher'
    subject: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    recipients: Mapped[list] = mapped_column(JSON, default=list)  # [{name, contact}]
    sent_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))
    status: Mapped[str] = mapped_column(String(20), default='simulated')
    sent_by: Mapped[User | None] = relationship()


class GeneratedReport(Base):
    """RI 8.1.2 / RI 13.1.2: history of generated reports."""
    __tablename__ = 'generated_reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    format: Mapped[str] = mapped_column(String(10))
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    user: Mapped[User] = relationship()


# --------------------------------------------------------------------------
# Branch manager (2026 design, actor Encargado)
# --------------------------------------------------------------------------

class RestockStatus(str, enum.Enum):
    REQUESTED = 'requested'
    RECEIVED = 'received'
    CANCELLED = 'cancelled'


class RestockOrder(Base):
    """Pedido de reposición (CU "Generar Pedido de Reposición", requisito 3.1.10b). When the
    goods arrive the order is received and the stock goes up in the same transaction."""
    __tablename__ = 'restock_orders'
    id: Mapped[int] = mapped_column(primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'), index=True)
    supplier: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[RestockStatus] = mapped_column(_enum(RestockStatus), default=RestockStatus.REQUESTED)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'))

    branch: Mapped[Branch] = relationship()
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    closed_by: Mapped[User | None] = relationship(foreign_keys=[closed_by_id])
    items: Mapped[list[RestockItem]] = relationship(back_populates='order', cascade='all, delete-orphan')


class RestockItem(Base):
    __tablename__ = 'restock_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('restock_orders.id', ondelete='CASCADE'), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey('products.id'))
    quantity: Mapped[int] = mapped_column(Integer)
    order: Mapped[RestockOrder] = relationship(back_populates='items')
    product: Mapped[Product] = relationship()


class LogbookEntry(Base):
    """Novedades internas (CU "Registrar Novedades", requisito 3.1.9): absences, incidents
    and shift changes, linked to an employee or a class when it applies."""
    __tablename__ = 'logbook_entries'
    id: Mapped[int] = mapped_column(primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey('branches.id'), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # absence, incident, shift_change, other
    description: Mapped[str] = mapped_column(Text)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey('employees.id'))
    class_session_id: Mapped[int | None] = mapped_column(ForeignKey('class_sessions.id'))
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))

    branch: Mapped[Branch] = relationship()
    employee: Mapped[Employee | None] = relationship()
    class_session: Mapped[ClassSession | None] = relationship()
    created_by: Mapped[User] = relationship()


# --------------------------------------------------------------------------
# Class planning (prototype 2026: Catálogo de ejercicios, Planificaciones)
# --------------------------------------------------------------------------

class Exercise(Base):
    """Catálogo maestro de ejercicios: shared by the teachers. Retiring an exercise keeps it in
    the plans that already use it."""
    __tablename__ = 'exercises'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    duration_min: Mapped[int] = mapped_column(Integer)
    sets: Mapped[int] = mapped_column(Integer)
    intensity: Mapped[str] = mapped_column(String(10))  # low, medium, high
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class ClassPlan(Base):
    """Planificación de clase: an ordered list of exercises a teacher prepares and assigns to
    their classes. Each line starts with the catalog values and can be adjusted."""
    __tablename__ = 'class_plans'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    teacher_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    teacher: Mapped[Employee] = relationship()
    items: Mapped[list[ClassPlanItem]] = relationship(back_populates='plan', cascade='all, delete-orphan',
                                                        order_by='ClassPlanItem.position')


class ClassPlanItem(Base):
    __tablename__ = 'class_plan_items'
    __table_args__ = (UniqueConstraint('plan_id', 'position'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey('class_plans.id', ondelete='CASCADE'), index=True)
    position: Mapped[int] = mapped_column(Integer)
    exercise_id: Mapped[int] = mapped_column(ForeignKey('exercises.id'))
    duration_min: Mapped[int] = mapped_column(Integer)
    sets: Mapped[int] = mapped_column(Integer)
    intensity: Mapped[str] = mapped_column(String(10))
    plan: Mapped[ClassPlan] = relationship(back_populates='items')
    exercise: Mapped[Exercise] = relationship()
