"""Demo data: two branches, staff, ~120 members, payments, classes, stock and machines.

Everything is fictional (the scenario of the ERS is a cátedra case) and generated relative
to today's date, so the demo always looks current. Deterministic (fixed random seed).

    python -m app.seed             # loads the data if the database is empty
    python -m app.seed --reset     # deletes everything and loads it again
"""
import argparse
import random
import secrets
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from .config import get_settings
from .db import Base, SessionLocal, today
from .models import (Activity, Branch, CheckIn, ClassPlan, ClassPlanItem, ClassSession, ClassStatus, Coupon, Employee,
                     Enrollment, Exercise, HealthDeclaration, Incident, LogbookEntry, Machine, MachineStatus,
                     Maintenance, Member, MemberStatus, MemberStatusChange, Message, MovementKind, Payment, Product,
                     RestockItem, RestockOrder, RestockStatus, Role, Shift, Stock, StockMovement, Task, TaskStatus,
                     User, WorkDay)
from .security import hash_password
from .services.coupons import discount_for, split
from .services.fees import add_months, due_date, fee_status, month_start, paid_periods
from .services.health import QUESTIONS

DEMO_PASSWORD = 'squatgym'
FIRST = ['Agustina', 'Lucas', 'Martina', 'Mateo', 'Sofía', 'Benjamín', 'Valentina', 'Santiago', 'Camila', 'Joaquín',
         'Julieta', 'Tomás', 'Florencia', 'Facundo', 'Milagros', 'Franco', 'Rocío', 'Nicolás', 'Micaela', 'Gonzalo',
         'Lucía', 'Ezequiel', 'Paula', 'Ignacio', 'Carla', 'Matías', 'Belén', 'Federico', 'Antonella', 'Leandro',
         'Abril', 'Thiago', 'Brenda', 'Ramiro', 'Daiana', 'Emiliano', 'Pilar', 'Bruno', 'Ludmila', 'Maximiliano']
LAST = ['González', 'Rodríguez', 'Fernández', 'López', 'Martínez', 'Gómez', 'Romero', 'Benítez', 'Acosta', 'Ramírez',
        'Sosa', 'Ruiz', 'Torres', 'Álvarez', 'Ojeda', 'Silva', 'Vera', 'Duarte', 'Gauna', 'Cabrera', 'Aquino', 'Ayala',
        'Medina', 'Escobar', 'Leiva', 'Maidana', 'Quiroga', 'Ríos', 'Sánchez', 'Giménez', 'Molina', 'Correa']
STREETS = ['Av. Sarmiento', 'Av. Alberdi', 'Pellegrini', 'Santa María de Oro', 'Mitre', 'Av. Avalos', 'Brown',
           'Necochea', 'Av. 25 de Mayo', 'Güemes', 'Ameghino', 'Av. Hernandarias']


def _dt(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=get_settings().tz)


class Seeder:
    def __init__(self, db: Session, password: str = DEMO_PASSWORD):
        self.db = db
        self.password = password
        self.rnd = random.Random(2025)
        self.today = today()
        self.now = datetime.now(get_settings().tz)
        self.dnis: set[str] = set()

    def dni(self, low=20_000_000, high=46_000_000) -> str:
        while True:
            value = str(self.rnd.randint(low, high))
            if value not in self.dnis:
                self.dnis.add(value)
                return value

    def phone(self) -> str:
        return f'362 4{self.rnd.randint(100000, 999999)}'

    def run(self) -> None:
        db = self.db
        centro = Branch(name='Centro', address='Calle French 414, Resistencia', phone='362 4400414')
        laprida = Branch(name='Laprida', address='Av. Laprida 405, Resistencia', phone='362 4400405')
        db.add_all([centro, laprida])
        self.branches = [centro, laprida]
        acts = [Activity(name='Musculación', kind='gym', monthly_fee=Decimal('28000'),
                         description='Sala de musculación con asesor de turno'),
                Activity(name='Zumba', kind='group', monthly_fee=Decimal('22000'), description='Clase grupal de baile'),
                Activity(name='Aeróbicos', kind='group', monthly_fee=Decimal('22000'),
                         description='Clase grupal aeróbica'),
                Activity(name='Cardio', kind='group', monthly_fee=Decimal('24000'),
                         description='Entrenamiento cardiovascular en grupo')]
        db.add_all(acts)
        self.activities = acts
        db.flush()
        self.staff()
        self.members()
        self.payments()
        self.portal_user()
        self.classes()
        self.checkins()
        self.stock()
        self.machines()
        self.extras()
        # 2026 design. New data goes last so the random data above stays the same.
        self.health_declarations()
        self.portal_classes()
        self.manager_records()
        self.coupons()
        self.class_plans()
        self.older_activity()
        db.commit()

    # ---- staff and users ----------------------------------------------------
    def staff(self) -> None:
        db, rnd = self.db, self.rnd
        centro, laprida = self.branches
        people = [  # (first, last, job, branch, username)
            ('Melisa', 'López', Role.MANAGER, centro, 'gerencia'),
            ('Tomás', 'López', Role.MANAGER, laprida, 'gerencia2'),
            ('Rocío', 'Benítez', Role.BRANCH_MANAGER, centro, 'encargado'),
            ('Diego', 'Ayala', Role.BRANCH_MANAGER, laprida, 'encargado.laprida'),
            ('Natalia', 'Sosa', Role.SECRETARY, centro, 'secretaria'),
            ('Gabriela', 'Leiva', Role.SECRETARY, laprida, 'secretaria.laprida'),
            ('Ramiro', 'Ojeda', Role.ADVISOR, centro, 'asesor'),
            ('Lautaro', 'Vera', Role.ADVISOR, centro, None),
            ('Iván', 'Gauna', Role.ADVISOR, laprida, 'asesor.laprida'),
            ('Valeria', 'Romero', Role.TEACHER, centro, 'profesora'),
            ('Pablo', 'Acosta', Role.TEACHER, centro, None),
            ('Celeste', 'Duarte', Role.TEACHER, laprida, None),
            ('Hernán', 'Cabrera', Role.TEACHER, laprida, None),
            ('Oscar', 'Medina', Role.MAINTENANCE, centro, 'mantenimiento'),
        ]
        self.employees: dict[str, Employee] = {}
        self.users: dict[str, User] = {}
        for first, last, job, branch, username in people:
            emp = Employee(first_name=first, last_name=last, dni=self.dni(25_000_000, 40_000_000), job=job,
                           branch=branch, phone=self.phone(),
                           email=f'{first.lower()}.{last.lower().replace("ó", "o")}@squatgym.example')
            db.add(emp)
            self.employees[f'{first} {last}'] = emp
            if job == Role.ADVISOR or job == Role.SECRETARY:
                hours = [(7, 15), (15, 23)] if job == Role.ADVISOR else [(8, 16)]
                start, end = rnd.choice(hours)
                emp.shifts = [Shift(branch=branch, weekday=d, start_time=time(start), end_time=time(end))
                              for d in range(6)]
            elif job == Role.TEACHER:
                emp.shifts = [Shift(branch=branch, weekday=d, start_time=time(17), end_time=time(22))
                              for d in (0, 2, 4)]
            elif job == Role.MAINTENANCE:
                emp.shifts = [Shift(branch=b, weekday=d, start_time=time(9), end_time=time(13))
                              for d, b in ((1, centro), (3, laprida), (5, centro))]
            if username:
                db.flush()
                user = User(username=username, full_name=f'{first} {last}', password_hash=hash_password(self.password),
                            role=job, branch=branch, employee_id=emp.id)
                db.add(user)
                self.users[username] = user
        db.flush()

    # ---- members --------------------------------------------------------------
    def members(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        self.member_list: list[Member] = []
        weights = [55, 15, 12, 18]
        for i in range(120):
            branch = self.branches[0] if i < 70 else self.branches[1]
            first, last = rnd.choice(FIRST), rnd.choice(LAST)
            joined = t - timedelta(days=rnd.randint(20, 600))
            roll = rnd.random()
            if roll < 0.04:
                cert = None
            elif roll < 0.12:
                cert = t - timedelta(days=rnd.randint(1, 90))
            elif roll < 0.18:
                cert = t + timedelta(days=rnd.randint(0, 6))
            else:
                cert = t + timedelta(days=rnd.randint(20, 330))
            email_user = f'{first}.{last}'.lower()
            for a, b in (('á', 'a'), ('é', 'e'), ('í', 'i'), ('ó', 'o'), ('ú', 'u'), ('ñ', 'n')):
                email_user = email_user.replace(a, b)
            member = Member(
                first_name=first, last_name=last, dni=self.dni(),
                birth_date=None if rnd.random() < 0.06 else date(rnd.randint(1970, 2008), rnd.randint(1, 12),
                                                                 rnd.randint(1, 28)),
                address=f'{rnd.choice(STREETS)} {rnd.randint(100, 2900)}', phone=self.phone(),
                email=None if rnd.random() < 0.08 else f'{email_user}{rnd.randint(1, 99)}@example.com',
                activity=rnd.choices(self.activities, weights)[0], branch=branch, joined_on=joined,
                medical_certificate_until=cert)
            member.status_history = [MemberStatusChange(status=MemberStatus.ACTIVE, at=joined, reason='Alta')]
            if rnd.random() < 0.07 and joined < t - timedelta(days=120):
                left = joined + timedelta(days=rnd.randint(40, (t - joined).days - 30))
                member.status = MemberStatus.INACTIVE
                member.status_history.append(MemberStatusChange(status=MemberStatus.INACTIVE, at=left,
                                                                reason=rnd.choice(['Mudanza', 'Motivos económicos',
                                                                                   'Lesión', None])))
            db.add(member)
            self.member_list.append(member)
        db.flush()

    # ---- member portal (2026 design) -------------------------------------------------
    def portal_user(self) -> None:
        """User "socio": a member of Centro who takes Cardio (so the portal has classes to show) and has an overdue
        fee, to try the CU "Realizar Pago"."""
        db, t = self.db, self.today
        paid = paid_periods(db, [m.id for m in self.member_list])
        candidates = [m for m in self.member_list
                      if m.status == MemberStatus.ACTIVE and m.branch is self.branches[0]
                      and m.activity.name == 'Cardio'
                      and m.medical_certificate_until and m.medical_certificate_until > t + timedelta(days=30)]
        member = next((m for m in candidates if fee_status(m, paid[m.id], t).overdue), None)
        if member is None:  # make one: remove the payments of the last two months
            member = candidates[0]
            for p in db.scalars(select(Payment).where(Payment.member_id == member.id,
                                                      Payment.period >= add_months(month_start(t), -1))):
                db.delete(p)
            db.flush()
        user = User(username='socio', full_name=f'{member.first_name} {member.last_name}', role=Role.MEMBER,
                    member_id=member.id, branch=member.branch, password_hash=hash_password(self.password))
        db.add(user)
        self.users['socio'] = user
        db.flush()

    def health_declarations(self) -> None:
        """Most active members have a health declaration; some are older than a year and a few
        report something. The "socio" user has none, so the demo shows how to complete it."""
        db, rnd, t = self.db, self.rnd, self.today
        portal = self.users['socio'].member_id
        notes = {'injuries': 'Operación de rodilla derecha hace dos años; sin dolor.',
                 'blood_pressure': 'Presión alta controlada con medicación.',
                 'chronic': 'Asma leve; uso inhalador antes de entrenar.',
                 'medication': 'Antihipertensivo diario.'}
        for m in self.member_list:
            if m.status != MemberStatus.ACTIVE or m.id == portal or rnd.random() < 0.12:
                continue
            answers = {key: False for key in QUESTIONS}
            details = None
            if rnd.random() < 0.18:
                key = rnd.choice(list(notes))
                answers[key] = True
                details = notes[key]
            at = _dt(t - timedelta(days=rnd.randint(5, 420)), rnd.randint(8, 21), rnd.randint(0, 59))
            db.add(HealthDeclaration(member_id=m.id, submitted_at=at, answers=answers, details=details,
                                     emergency_contact=f'{rnd.choice(FIRST)} {m.last_name}',
                                     emergency_phone=self.phone(), signature=f'{m.first_name} {m.last_name}'))
        db.flush()

    def portal_classes(self) -> None:
        """The "socio" user takes every class of their activity and branch, so the schedule and
        the attendance history of the portal have data."""
        db, rnd, t = self.db, self.rnd, self.today
        member = db.get(Member, self.users['socio'].member_id)
        for s in self.sessions:
            if s.activity_id != member.activity_id or s.branch_id != member.branch_id:
                continue
            if any(e.member_id == member.id for e in s.enrollments):
                continue
            past = s.day < t
            s.enrollments.append(Enrollment(member=member, attended=(rnd.random() < 0.75) if past else None))
        db.flush()

    def manager_records(self) -> None:
        """Branch manager (2026 design): restock orders, logbook entries and confirmed work days."""
        db, t = self.db, self.today
        manager, centro = self.users['encargado'], self.branches[0]
        products = {p.name: p for p in db.scalars(select(Product))}
        received = RestockOrder(branch=centro, supplier='Distribuidora del Nordeste', created_by_id=manager.id,
                                created_at=_dt(t - timedelta(days=9), 10), status=RestockStatus.RECEIVED,
                                closed_at=_dt(t - timedelta(days=6), 11), closed_by_id=manager.id,
                                items=[RestockItem(product=products['Agua mineral 500 ml'], quantity=48),
                                       RestockItem(product=products['Bebida isotónica 500 ml'], quantity=24)])
        db.add(received)
        db.flush()
        for item in received.items:
            db.add(StockMovement(at=received.closed_at, kind=MovementKind.PURCHASE, product=item.product,
                                 branch=centro, quantity=item.quantity, reference=f'PR-{received.id}', user=manager))
        db.add(RestockOrder(branch=centro, supplier='Suplementos Chaco', created_by_id=manager.id,
                            created_at=_dt(t - timedelta(days=1), 17), notes='Entregar antes del viernes',
                            items=[RestockItem(product=products['Proteína whey 1 kg'], quantity=6),
                                   RestockItem(product=products['Creatina 300 g'], quantity=4)]))
        e = self.employees
        entries = [(12, 'absence', 'Avisó que no viene por enfermedad; Pablo Acosta cubre la clase.',
                    e['Valeria Romero']),
                   (8, 'incident', 'Se cortó la luz 20 minutos en el Salón 2 durante la clase de Cardio.', None),
                   (5, 'shift_change', 'Cambia el turno del jueves con el asesor de la tarde por esta semana.', None),
                   (2, 'other', 'Llegó el nuevo equipo de música para el Salón 1.', None)]
        for back, kind, description, employee in entries:
            db.add(LogbookEntry(branch=centro, at=_dt(t - timedelta(days=back), 9, 30), kind=kind,
                                description=description,
                                employee=employee, created_by_id=manager.id))
        # Work days older than three days are already confirmed by the branch manager.
        for w in db.scalars(select(WorkDay).where(WorkDay.day < t - timedelta(days=3), WorkDay.check_out.is_not(None))):
            w.confirmed_at, w.confirmed_by_id = _dt(w.day + timedelta(days=1), 9), manager.id
        db.flush()

    def coupons(self) -> None:
        """Kiosk coupons (TPI 1 2026): one in force, one for Centro with a limit, one expired and
        one programmed; some recent sales used the first one."""
        db, rnd, t = self.db, self.rnd, self.today
        manager, centro = self.users['gerencia'], self.branches[0]
        welcome = Coupon(code='BIENVENIDA10', description='10 % en la primera compra del mes', kind='percent',
                         value=Decimal('10'), valid_from=t - timedelta(days=30), valid_until=t + timedelta(days=60),
                         created_by_id=manager.id)
        db.add_all([welcome,
                    Coupon(code='SOCIO2000', description='$ 2.000 menos en suplementos', kind='amount',
                           value=Decimal('2000'), valid_from=t - timedelta(days=10), valid_until=t + timedelta(days=20),
                           branch=centro, max_uses=30, created_by_id=manager.id),
                    Coupon(code='VERANO25', description='25 % en indumentaria (temporada pasada)', kind='percent',
                           value=Decimal('25'), valid_from=t - timedelta(days=120), valid_until=t - timedelta(days=40),
                           created_by_id=manager.id),
                    Coupon(code='NAVIDAD15', description='15 % en todo el kiosco para las fiestas', kind='percent',
                           value=Decimal('15'), valid_from=t + timedelta(days=15), valid_until=t + timedelta(days=31),
                           created_by_id=manager.id)])
        db.flush()
        recent = db.scalars(select(StockMovement).where(StockMovement.kind == MovementKind.SALE,
                                                        StockMovement.at >= _dt(t - timedelta(days=25), 0))
                            .order_by(StockMovement.at))
        sales: dict[str, list[StockMovement]] = {}
        for m in recent:
            sales.setdefault(m.reference, []).append(m)
        for reference in [r for r in sales if rnd.random() < 0.2]:
            lines = sales[reference]
            amounts = [-m.quantity * m.unit_price for m in lines]
            shares = split(discount_for(welcome, sum(amounts, Decimal(0))), amounts)
            for m, share in zip(lines, shares, strict=True):
                m.coupon_id, m.discount = welcome.id, share
        db.flush()

    def class_plans(self) -> None:
        """Class planning (prototype 2026): the exercise catalog and a plan per teacher and
        activity, assigned to the classes of that teacher and activity."""
        db, t = self.db, self.today
        catalog = [('Entrada en calor articular', 8, 1, 'low'), ('Marcha y desplazamientos laterales', 5, 2, 'low'),
                   ('Coreografía básica', 12, 3, 'medium'), ('Coreografía con giros', 10, 3, 'high'),
                   ('Saltos en el lugar', 4, 4, 'high'), ('Step básico', 10, 3, 'medium'),
                   ('Burpees', 3, 4, 'high'), ('Sentadillas con peso corporal', 5, 4, 'medium'),
                   ('Estocadas alternadas', 5, 3, 'medium'), ('Bicicleta fija por intervalos', 15, 4, 'high'),
                   ('Plancha abdominal', 3, 3, 'medium'), ('Trote suave', 8, 1, 'low'),
                   ('Elongación final', 7, 1, 'low'), ('Respiración y vuelta a la calma', 4, 1, 'low')]
        exercises = {name: Exercise(name=name, duration_min=d, sets=n, intensity=i) for name, d, n, i in catalog}
        db.add_all(exercises.values())
        db.flush()
        e = self.employees
        plans = {
            ('Valeria Romero', 'Zumba'): ('Zumba: coreografías de la semana',
                                          ['Entrada en calor articular', 'Marcha y desplazamientos laterales',
                                           'Coreografía básica', 'Coreografía con giros', 'Elongación final']),
            ('Pablo Acosta', 'Aeróbicos'): ('Aeróbicos de bajo impacto',
                                            ['Entrada en calor articular', 'Step básico',
                                             'Sentadillas con peso corporal', 'Estocadas alternadas',
                                             'Elongación final']),
            ('Pablo Acosta', 'Cardio'): ('Cardio por intervalos',
                                         ['Trote suave', 'Bicicleta fija por intervalos', 'Burpees',
                                          'Saltos en el lugar', 'Plancha abdominal',
                                          'Respiración y vuelta a la calma']),
        }
        for (teacher, activity), (name, steps) in plans.items():
            plan = ClassPlan(name=name, teacher=e[teacher], updated_at=_dt(t - timedelta(days=20), 19),
                             items=[ClassPlanItem(position=n, exercise=exercises[x],
                                                  duration_min=exercises[x].duration_min,
                                                  sets=exercises[x].sets, intensity=exercises[x].intensity)
                                    for n, x in enumerate(steps, start=1)])
            db.add(plan)
            for session in self.sessions:
                if session.teacher is e[teacher] and session.activity.name == activity:
                    session.plan = plan
        db.flush()

    def older_activity(self) -> None:
        """Entries and sales before the ones above, up to six months ago: the dashboard compares each period with the
        one before, and the longest one has 90 days."""
        db, rnd, t = self.db, self.rnd, self.today
        hours = [7, 8, 9, 10, 12, 13, 17, 18, 18, 19, 19, 20, 21, 22]
        advisors = {self.branches[0].id: self.users['asesor'].id, self.branches[1].id: self.users['asesor.laprida'].id}
        actives = [(m, rnd.choice([0.05, 0.2, 0.35, 0.5, 0.65])) for m in self.member_list
                   if m.status == MemberStatus.ACTIVE]
        entries = []
        for back in range(185, 45, -1):
            day = t - timedelta(days=back)
            if day.weekday() == 6:
                continue
            for m, frequency in actives:
                if day < m.joined_on or rnd.random() > frequency:
                    continue
                blocked = ['Cuota vencida'] if rnd.random() < 0.13 else []
                entries.append(dict(member_id=m.id, branch_id=m.branch_id, allowed=not blocked, reasons=blocked,
                                    at=_dt(day, rnd.choice(hours), rnd.randint(0, 59)),
                                    registered_by_id=advisors[m.branch_id]))
        db.execute(insert(CheckIn), entries)
        products = list(db.scalars(select(Product).order_by(Product.id)))
        sellers = {self.branches[0].id: self.users['secretaria'].id,
                   self.branches[1].id: self.users['secretaria.laprida'].id}
        sales = []
        for back in range(185, 60, -1):
            day = t - timedelta(days=back)
            for _ in range(rnd.randint(4, 12) if day.weekday() != 6 else 0):
                branch, p = rnd.choice(self.branches), rnd.choices(products, [30, 20, 18, 4, 3, 4, 3, 3, 4])[0]
                sales.append(dict(at=_dt(day, rnd.randint(8, 21), rnd.randint(0, 59)), kind=MovementKind.SALE,
                                  product_id=p.id, branch_id=branch.id, unit_price=p.price, user_id=sellers[branch.id],
                                  quantity=-(1 if p.price > 5000 else rnd.randint(1, 3)),
                                  reference=f'V-{day:%Y%m%d}-{secrets.token_hex(3).upper()}'))
        db.execute(insert(StockMovement), sales)

    # ---- payments -------------------------------------------------------------
    def payments(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        secretaries = [self.users['secretaria'], self.users['secretaria.laprida']]
        methods = ['cash', 'cash', 'transfer', 'transfer', 'debit', 'mercadopago', 'credit']
        self.debtors = set()
        for m in self.member_list:
            last_period = month_start(t)
            if m.status == MemberStatus.INACTIVE:
                last_period = month_start(m.status_history[-1].at)
            skip_last = 0
            r = rnd.random()
            if m.status == MemberStatus.ACTIVE and r < 0.16:
                skip_last = rnd.choice([1, 1, 2, 3])  # debtors
                self.debtors.add(m.id)
            elif m.status == MemberStatus.ACTIVE and t.day <= get_settings().fee_due_day and r < 0.45:
                skip_last = 1  # current month not paid yet but not overdue
            period = month_start(m.joined_on)
            periods = []
            while period <= last_period:
                periods.append(period)
                period = add_months(period, 1)
            if skip_last:
                periods = periods[:-skip_last]
            registrar = secretaries[0] if m.branch is self.branches[0] else secretaries[1]
            for p in periods:
                paid_day = min(due_date(p) - timedelta(days=rnd.randint(0, 9)), t)
                paid_day = max(paid_day, p)
                if paid_day > t:
                    continue
                db.add(Payment(member=m, period=p, amount=m.activity.monthly_fee, method=rnd.choice(methods),
                               paid_at=min(_dt(paid_day, rnd.randint(8, 21), rnd.randint(0, 59)), self.now),
                               branch=m.branch,
                               registered_by=registrar))
        # One corrected payment (voided and registered again) to show RSW 3.1.4.
        sample = next(m for m in self.member_list if m.status == MemberStatus.ACTIVE and m.id not in self.debtors)
        db.flush()
        last = db.scalar(select(Payment).where(Payment.member_id == sample.id).order_by(Payment.period.desc()))
        if last:
            last.voided, last.void_reason = True, 'Se cargó un importe incorrecto'
            db.flush()
            db.add(Payment(member=sample, period=last.period, amount=last.amount, method='transfer',
                           paid_at=min(last.paid_at + timedelta(minutes=12), self.now), branch=last.branch,
                           registered_by=self.users['encargado']))
        db.flush()

    # ---- classes ----------------------------------------------------------------
    def classes(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        by_name = {a.name: a for a in self.activities}
        e = self.employees
        templates = [  # (activity, branch index, teacher, room, weekday, hour)
            ('Zumba', 0, 'Valeria Romero', 'Salón 1', 0, 18), ('Zumba', 0, 'Valeria Romero', 'Salón 1', 2, 18),
            ('Aeróbicos', 0, 'Pablo Acosta', 'Salón 1', 1, 19), ('Aeróbicos', 0, 'Pablo Acosta', 'Salón 1', 3, 19),
            ('Cardio', 0, 'Pablo Acosta', 'Salón 2', 4, 18), ('Zumba', 1, 'Celeste Duarte', 'Salón A', 1, 18),
            ('Cardio', 1, 'Hernán Cabrera', 'Salón A', 0, 20), ('Aeróbicos', 1, 'Celeste Duarte', 'Salón A', 3, 18),
            ('Cardio', 1, 'Hernán Cabrera', 'Salón A', 5, 10),
        ]
        start = t - timedelta(days=t.weekday() + 21)
        self.sessions: list[ClassSession] = []
        group_members = [m for m in self.member_list if m.status == MemberStatus.ACTIVE]
        for week in range(6):
            for act, bi, teacher, room, weekday, hour in templates:
                day = start + timedelta(weeks=week, days=weekday)
                session = ClassSession(activity=by_name[act], branch=self.branches[bi], teacher=e[teacher], room=room,
                                       day=day, start_time=time(hour), end_time=time(hour + 1), capacity=20)
                pool = [m for m in group_members if m.branch is self.branches[bi]
                        and (m.activity.name == act or rnd.random() < 0.08)]
                chosen = rnd.sample(pool, min(len(pool), rnd.randint(6, 19)))
                past = day < t
                session.enrollments = [Enrollment(member=m, attended=(rnd.random() < 0.82) if past else None)
                                       for m in chosen]
                if past:
                    session.status = ClassStatus.DONE
                db.add(session)
                self.sessions.append(session)
        future = [s for s in self.sessions if s.day > t + timedelta(days=2)]
        cancelled = future[0]
        cancelled.status, cancelled.cancel_reason = ClassStatus.CANCELLED, 'Corte de luz programado en la zona'
        db.flush()

    # ---- check-ins and work days -------------------------------------------------
    def checkins(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        advisors = {0: self.users['asesor'], 1: self.users['asesor.laprida']}
        actives = [m for m in self.member_list if m.status == MemberStatus.ACTIVE]
        frequency = {m.id: rnd.choice([0.05, 0.25, 0.4, 0.55, 0.7]) for m in actives}
        for back in range(45, -1, -1):
            day = t - timedelta(days=back)
            if day.weekday() == 6:
                continue
            for m in actives:
                if day < m.joined_on or rnd.random() > frequency[m.id]:
                    continue
                bi = 0 if m.branch is self.branches[0] else 1
                blocked = []
                if m.id in self.debtors and back < 20 and rnd.random() < 0.5:
                    blocked = ['Cuota vencida']
                elif m.medical_certificate_until and m.medical_certificate_until < day:
                    blocked = [f'Certificado médico vencido el {m.medical_certificate_until:%d/%m/%Y}']
                hour = rnd.choice([7, 8, 9, 10, 12, 13, 17, 18, 18, 19, 19, 20, 21, 22])
                at = _dt(day, hour, rnd.randint(0, 59))
                if at > self.now:
                    continue
                db.add(CheckIn(member=m, branch=m.branch, at=at,
                               allowed=not blocked, reasons=blocked, registered_by=advisors[bi]))
        registrar = self.users['encargado']
        for emp in self.employees.values():
            for back in range(30, 0, -1):
                day = t - timedelta(days=back)
                shift = next((s for s in emp.shifts if s.weekday == day.weekday()), None)
                if shift is None or rnd.random() < 0.06:
                    continue
                late = rnd.choice([0, 0, 0, 5, 10, 20])
                db.add(WorkDay(employee=emp, branch=shift.branch, day=day,
                               check_in=time(shift.start_time.hour, late), check_out=shift.end_time,
                               registered_by_id=registrar.id))
        db.flush()

    # ---- stock --------------------------------------------------------------------
    def stock(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        items = [('Agua mineral 500 ml', 'drink', 900, 12, True), ('Bebida isotónica 500 ml', 'drink', 1800, 10, True),
                 ('Barra proteica', 'supplement', 2200, 8, True), ('Proteína whey 1 kg', 'supplement', 38000, 3, True),
                 ('Creatina 300 g', 'supplement', 26000, 3, True), ('Remera SquatGym', 'clothing', 15000, 4, False),
                 ('Musculosa SquatGym', 'clothing', 13000, 4, False), ('Toalla de mano', 'clothing', 7000, 5, False),
                 ('Shaker 600 ml', 'other', 6500, 4, False)]
        products = []
        for name, cat, price, min_stock, perishable in items:
            p = Product(name=name, category=cat, price=Decimal(price), min_stock=min_stock, perishable=perishable)
            db.add(p)
            products.append(p)
        db.flush()
        secretary = {0: self.users['secretaria'], 1: self.users['secretaria.laprida']}
        stocks = {}
        for bi, branch in enumerate(self.branches):
            for p in products:
                qty = rnd.randint(p.min_stock + 8, p.min_stock + 40)
                expires = t + timedelta(days=rnd.randint(60, 300)) if p.perishable else None
                s = Stock(product=p, branch=branch, quantity=qty, expires_on=expires)
                db.add(s)
                stocks[(p.id, bi)] = s
                db.add(StockMovement(at=_dt(t - timedelta(days=62), 10), kind=MovementKind.PURCHASE, product=p,
                                     branch=branch, quantity=qty + 30, user=secretary[bi]))
        # Sales of the last 60 days (some to identified members, for purchase trends).
        for back in range(60, -1, -1):
            day = t - timedelta(days=back)
            for _ in range(rnd.randint(4, 12) if day.weekday() != 6 else 0):  # closed on Sundays
                bi = rnd.randint(0, 1)
                p = rnd.choices(products, [30, 20, 18, 4, 3, 4, 3, 3, 4])[0]
                qty = 1 if p.price > 5000 else rnd.randint(1, 3)
                stock = stocks[(p.id, bi)]
                if stock.quantity - qty < 0:
                    continue
                buyer = rnd.choice(self.member_list) if rnd.random() < 0.45 else None
                at = _dt(day, rnd.randint(8, 21), rnd.randint(0, 59))
                if at > self.now:
                    continue
                db.add(StockMovement(at=at, kind=MovementKind.SALE,
                                     product=p, branch=self.branches[bi], quantity=-qty, unit_price=p.price,
                                     member=buyer, reference=f'V-{day:%Y%m%d}-{secrets.token_hex(3).upper()}',
                                     user=secretary[bi],
                                     method=rnd.choices(['cash', 'transfer', 'qr', 'card'], [5, 3, 2, 2])[0]))
        # Alerts to show: low stock and a product about to expire.
        stocks[(products[3].id, 1)].quantity = 2
        stocks[(products[1].id, 0)].quantity = 6
        stocks[(products[2].id, 0)].expires_on = t + timedelta(days=12)
        # A transfer between branches.
        ref = f'T-{t - timedelta(days=9):%Y%m%d}-{secrets.token_hex(3).upper()}'
        for bi, sign in ((0, -1), (1, 1)):
            db.add(StockMovement(at=_dt(t - timedelta(days=9), 11), kind=MovementKind.TRANSFER_OUT if sign < 0
                                 else MovementKind.TRANSFER_IN, product=products[5], branch=self.branches[bi],
                                 quantity=6 * sign, reference=ref, user=self.users['encargado']))
        db.flush()

    # ---- machines -----------------------------------------------------------------
    def machines(self) -> None:
        db, rnd, t = self.db, self.rnd, self.today
        kinds = [('Cinta de correr', 'Randers'), ('Bicicleta fija', 'Movement'), ('Elíptica', 'Randers'),
                 ('Prensa 45°', 'Gym Bit'), ('Banco plano', 'Gym Bit'), ('Multiestación', 'Movement'),
                 ('Remo', 'Concept2'), ('Máquina Smith', 'Gym Bit'), ('Polea alta', 'Movement')]
        maintenance = self.users['mantenimiento']
        advisor = self.users['asesor']
        self.machine_list = []
        for bi, branch in enumerate(self.branches):
            for n, (kind, brand) in enumerate(kinds, start=1):
                bought = t - timedelta(days=rnd.randint(200, 1400))
                m = Machine(code=f'{"CEN" if bi == 0 else "LAP"}-{n:02d}', kind=kind, brand=brand,
                            model=f'{brand[:3].upper()}-{rnd.randint(100, 900)}', branch=branch,
                            location='Sala de musculación' if n > 3 else 'Sector cardio', purchased_on=bought,
                            warranty_until=bought + timedelta(days=730),
                            next_service_on=t + timedelta(days=rnd.randint(-5, 90)))
                db.add(m)
                self.machine_list.append(m)
                db.add(Maintenance(machine=m, done_on=t - timedelta(days=rnd.randint(30, 120)), kind='preventive',
                                   description='Service preventivo: lubricación, ajuste y limpieza',
                                   cost=Decimal(rnd.randint(15, 60) * 1000), done_by='Servicio técnico Randers',
                                   registered_by_id=maintenance.id))
        # Warranty about to expire, and one machine with recurring problems.
        self.machine_list[0].warranty_until = t + timedelta(days=18)
        treadmill = self.machine_list[0]
        for days, desc in ((70, 'La banda patina al subir la velocidad'), (35, 'Ruido fuerte en el motor'),
                           (4, 'Se detiene sola a los pocos minutos')):
            db.add(Incident(machine=treadmill, reported_at=_dt(t - timedelta(days=days), 19), reported_by=advisor,
                            description=desc, resolved=days > 10,
                            resolved_at=_dt(t - timedelta(days=days - 2), 11) if days > 10 else None,
                            resolution='Se ajustó la banda y se cambió la correa' if days > 10 else None))
        treadmill.status = MachineStatus.OUT_OF_SERVICE
        db.add(Incident(machine=self.machine_list[12], reported_at=_dt(t - timedelta(days=2), 9),
                        reported_by=self.users['asesor.laprida'], description='Cable de la polea deshilachado'))
        db.flush()

    # ---- tasks and messages -----------------------------------------------------
    def extras(self) -> None:
        db, t = self.db, self.today
        boss = self.users['encargado']
        db.add_all([
            Task(title='Control de mercadería del kiosco', description='Contar stock de bebidas y suplementos',
                 branch=self.branches[0], assigned_to=self.users['secretaria'], created_by=boss, due_on=t,
                 status=TaskStatus.PENDING),
            Task(title='Limpieza profunda de la sala', branch=self.branches[0], assigned_to=self.users['asesor'],
                 created_by=boss, due_on=t - timedelta(days=2), status=TaskStatus.DONE,
                 done_at=_dt(t - timedelta(days=2), 21)),
            Task(title='Revisar cinta CEN-01', description='Se detiene sola; evaluar si hay que llamar al técnico',
                 branch=self.branches[0], assigned_to=self.users['mantenimiento'], created_by=boss,
                 due_on=t + timedelta(days=1)),
            Task(title='Llamar a socios con cuota vencida', branch=self.branches[0],
                 assigned_to=self.users['secretaria'], created_by=boss, due_on=t - timedelta(days=6),
                 status=TaskStatus.SUPERVISED, done_at=_dt(t - timedelta(days=6), 18),
                 supervised_by=boss, supervised_at=_dt(t - timedelta(days=5), 10),
                 supervision_note='Se contactó a todos; quedan 3 sin responder'),
        ])
        db.add(Message(channel='whatsapp', audience='members:all', subject='Horario especial por feriado',
                       body='El próximo feriado abrimos de 9 a 13 h en ambas sucursales.',
                       recipients=[{'name': f'{m.first_name} {m.last_name}', 'contact': m.phone}
                                   for m in self.member_list if m.status == MemberStatus.ACTIVE],
                       sent_by_id=self.users['gerencia'].id))
        db.flush()


def reset(db: Session) -> None:
    tables = ', '.join(t.name for t in Base.metadata.sorted_tables)
    db.execute(text(f'TRUNCATE {tables} RESTART IDENTITY CASCADE'))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description='Carga los datos de demostración.')
    parser.add_argument('--reset', action='store_true', help='borra todos los datos antes de cargar')
    args = parser.parse_args()
    with SessionLocal() as db:
        if args.reset:
            reset(db)
        elif db.scalar(select(User.id).limit(1)):
            print('La base ya tiene datos: no se cargó la demo (usá --reset para recargarla).')
            return
        # The password of the demo is public, so outside of it the users get one that is only shown here.
        password = DEMO_PASSWORD if get_settings().demo_mode else secrets.token_urlsafe(9)
        Seeder(db, password).run()
        print(f'Datos de demo cargados. Usuarios con contraseña "{password}": gerencia, encargado, secretaria, '
              'asesor, profesora, mantenimiento, y socio (portal del socio).')


if __name__ == '__main__':
    main()
