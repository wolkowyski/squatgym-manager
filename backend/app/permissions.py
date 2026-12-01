"""RNF 1.6 / RSW 10.1.2: what each role can do.

The matrix follows the "Características de los usuarios" section and the user
requirements of the ERS (who asks for each function).
"""
from .models import Role

M, BM, SEC, ADV, TEA, MNT = (Role.MANAGER, Role.BRANCH_MANAGER, Role.SECRETARY, Role.ADVISOR,
                             Role.TEACHER, Role.MAINTENANCE)
ALL = {M, BM, SEC, ADV, TEA, MNT}  # the staff; members only use their portal

PERMISSIONS: dict[str, set[Role]] = {
    # RU1
    'members.read': {M, BM, SEC, ADV, TEA},
    'members.write': {M, BM, SEC},
    # RU2 / RU15
    'checkins.write': {M, BM, SEC, ADV},
    'checkins.read': {M, BM, SEC, ADV},
    # RU3
    'payments.read': {M, BM, SEC},
    'payments.write': {M, BM, SEC},
    'payments.void': {M, BM},
    # RU4 / RU14
    'classes.read': ALL,
    'classes.write': {M, BM},
    'classes.attendance': {M, BM, TEA},
    # RU5
    'staff.read': {M, BM},
    'staff.write': {M, BM},
    'workdays.write': {M, BM, ADV},
    # RU6
    'stock.read': {M, BM, SEC},
    'stock.sell': {M, BM, SEC},
    'stock.write': {M, BM, SEC},
    # RU7 / RU15
    'machines.read': ALL,
    'machines.write': {M, BM, MNT},
    'incidents.write': {M, BM, MNT, ADV},
    # RU8 / RU13
    'reports.read': {M, BM},
    'dashboard.all_branches': {M},
    # RU9
    'messages.send': {M, BM, SEC},
    # RU10
    'users.manage': {M, BM},
    'tasks.assign': {M, BM},
    'audit.read': {M, BM},
    # 2026 design, actor Encargado: pedidos de reposición, novedades y asistencia de profesores
    'restock.write': {M, BM},
    'logbook.read': {M, BM, SEC},
    'logbook.write': {M, BM},
    'workdays.confirm': {M, BM},
    # TPI 1 2026: cupones del kiosco (they are created by management and applied at the sale)
    'coupons.write': {M, BM},
    # Prototype 2026: class planning. Teachers plan their own classes; managers see and fix all.
    'plans.write': {M, BM, TEA},
    # 2026 design, actor Alumno: "Consultar Estado de Cuenta" and "Realizar Pago" for themselves
    'portal.use': {Role.MEMBER},
}


def can(role: Role, permission: str) -> bool:
    return role in PERMISSIONS[permission]


def permissions_for(role: Role) -> list[str]:
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)
