import dayjs from 'dayjs'
import 'dayjs/locale/es'
import type { Intensity, Role } from './types'

dayjs.locale('es')

const moneyFormat = new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS', minimumFractionDigits: 2 })

export const money = (value: string | number | null | undefined) => moneyFormat.format(Number(value ?? 0))
/** Without the cents, for big figures: the exact amount is in the reports. */
export const pesos = (value: string | number) => money(Math.round(Number(value))).replace(/,00$/, '')
export const percent = (value: number) => `${value.toLocaleString('es-AR')} %`
export const fdate = (value: string | null | undefined) => (value ? dayjs(value).format('DD/MM/YYYY') : '—')
export const fdatetime = (value: string | null | undefined) => (value ? dayjs(value).format('DD/MM/YYYY HH:mm') : '—')
export const fperiod = (value: string) => {
  const text = dayjs(value).format('MMMM YYYY')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
export const ftime = (value: string) => value.slice(0, 5)
export const isoDay = (d: Date | dayjs.Dayjs | string) => dayjs(d).format('YYYY-MM-DD')

export const ROLE_LABEL: Record<Role, string> = {
  manager: 'Gerencia',
  branch_manager: 'Encargado/a',
  secretary: 'Secretaría',
  advisor: 'Asesor/a de turno',
  teacher: 'Profesor/a',
  maintenance: 'Mantenimiento',
  member: 'Socio',
}

/** The roles of the staff. A member gets access to the portal from their own page. */
export const STAFF_ROLES = (Object.keys(ROLE_LABEL) as Role[]).filter((r) => r !== 'member')

export const METHOD_LABEL: Record<string, string> = {
  cash: 'Efectivo', transfer: 'Transferencia', debit: 'Débito', credit: 'Crédito', mercadopago: 'Mercado Pago',
}

/** The ways to pay at the kiosk (TPI 1 2026). */
export const SALE_METHOD: Record<string, string> = { cash: 'Efectivo', transfer: 'Transferencia', qr: 'QR', card: 'Tarjeta' }

export const CATEGORY_LABEL: Record<string, string> = {
  drink: 'Bebida', clothing: 'Indumentaria', supplement: 'Suplemento', other: 'Otro',
}

export const MACHINE_STATUS: Record<string, { label: string; color: string }> = {
  operational: { label: 'Operativa', color: 'green' },
  under_repair: { label: 'En reparación', color: 'yellow' },
  out_of_service: { label: 'Fuera de servicio', color: 'red' },
}

export const MOVEMENT_LABEL: Record<string, string> = {
  purchase: 'Ingreso', sale: 'Venta', transfer_out: 'Transferencia enviada', transfer_in: 'Transferencia recibida',
  adjustment: 'Ajuste',
}

export const INTENSITY: Record<Intensity, { label: string; color: string; ink: string }> = {
  low: { label: 'Baja', color: 'green', ink: 'var(--good)' }, medium: { label: 'Media', color: 'yellow', ink: 'var(--warn)' },
  high: { label: 'Alta', color: 'red', ink: 'var(--bad)' },
}

export const WEEKDAYS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']

export const ACTION_LABEL: Record<string, string> = {
  create: 'Alta', update: 'Modificación', delete: 'Baja', void: 'Anulación', login: 'Inicio de sesión', login_blocked: 'Inicio bloqueado',
  search: 'Búsqueda', status: 'Cambio de estado', checkin: 'Ingreso', checkin_blocked: 'Ingreso bloqueado',
  cancel: 'Cancelación', enroll: 'Inscripción', unenroll: 'Baja de inscripción', attendance: 'Asistencia',
  shifts: 'Cambio de turnos', sale: 'Venta', transfer: 'Transferencia', purchase: 'Ingreso de mercadería',
  resolve: 'Resolución', send: 'Envío', done: 'Tarea completada', supervise: 'Supervisión',
  password_change: 'Cambio de contraseña', payment_rejected: 'Pago rechazado', portal_access: 'Acceso al portal', password_reset: 'Blanqueo de contraseña', check_out: 'Salida',
  count: 'Conteo de stock', confirm: 'Confirmación', receive: 'Recepción', plan: 'Planificación',
}

export const ENTITY_LABEL: Record<string, string> = {
  member: 'Socio', member_document: 'Documento', payment: 'Pago', class: 'Clase', employee: 'Empleado',
  workday: 'Jornada', task: 'Tarea', product: 'Producto', stock: 'Stock', machine: 'Máquina', incident: 'Incidencia',
  maintenance: 'Mantenimiento', message: 'Mensaje', user: 'Usuario', user_preferences: 'Preferencias',
  health_declaration: 'Declaración de salud', restock_order: 'Pedido de reposición', logbook: 'Novedad', coupon: 'Cupón',
  exercise: 'Ejercicio', class_plan: 'Planificación', activity: 'Actividad',
}

const DAYS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
/** "Lun a Vie" when they follow one another, or "Lun, Mié, Vie". */
export const dayList = (days: number[]) => (days.length > 2 && days.at(-1)! - days[0] === days.length - 1
  ? `${DAYS[days[0]]} a ${DAYS[days.at(-1)!]}` : days.map((d) => DAYS[d]).join(', '))
