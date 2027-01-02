// Shapes of the API responses (see backend/app/schemas.py).
export type Role = 'manager' | 'branch_manager' | 'secretary' | 'advisor' | 'teacher' | 'maintenance' | 'member'

export interface Me {
  id: number
  username: string
  full_name: string
  role: Role
  branch_id: number | null
  branch_name: string | null
  employee_id: number | null
  member_id: number | null
  must_change_password: boolean
  preferences: { email: boolean; in_app: boolean }
  permissions: string[]
  phone: string | null
  email: string | null
}

export interface Branch { id: number; name: string; address: string; phone: string | null }
export interface Activity { id: number; name: string; kind: string; description: string | null; monthly_fee: string; picture_id: number | null }
/** The cover: what anybody can know. `days` goes from 0, Monday. */
export interface Gym { branches: Branch[]; activities: (Activity & { days: number[] })[]; weekly_classes: number }
export interface Page<T> { items: T[]; total: number }
export interface Access { allowed: boolean; blocks: string[]; warnings: string[] }

export interface Fees {
  up_to_date: boolean
  overdue: string[]
  pending: string[]
  due_soon: boolean
  next_due: string | null
  debt: string
  paid_until: string | null
  overdue_since: string | null
  /** What each overdue month costs, with its surcharge. */
  overdue_fee: string
}

/** Account state of the final 2026 design (State pattern): AlDia or Moroso. */
export type AccountStateName = 'Al día' | 'Moroso'
export interface AccountState {
  name: AccountStateName
  allows_entry: boolean
  days_overdue: number
  grace_days: number
  last_day_allowed: string | null
}

export interface Member {
  id: number
  first_name: string
  last_name: string
  dni: string
  birth_date: string | null
  address: string | null
  phone: string | null
  email: string | null
  activity: Activity
  branch: Branch
  joined_on: string
  status: 'active' | 'inactive'
  medical_certificate_until: string | null
  notes: string | null
}

export interface MemberRow {
  id: number
  first_name: string
  last_name: string
  dni: string
  activity: string
  branch: string
  status: 'active' | 'inactive'
  fee_up_to_date: boolean
  debt: string
  account_state: AccountStateName
  medical_certificate_until: string | null
  access: Access
  last_visit: string | null
}

export interface DocumentInfo { id: number; kind: string; filename: string; content_type: string; size: number; uploaded_at: string }

export interface Month { period: string; state: 'paid' | 'overdue' | 'pending' | 'none' }

export interface MemberDetail {
  member: Member
  fees: Fees
  account_state: AccountState
  months: Month[]
  access: Access
  portal_username: string | null
  health_declaration: HealthDeclaration | null
  status_history: { status: 'active' | 'inactive'; at: string; reason: string | null }[]
  documents: DocumentInfo[]
}

export interface Payment {
  id: number
  member_id: number
  member_name: string
  period: string
  amount: string
  method: string
  paid_at: string
  branch: string
  registered_by: string
  voided: boolean
  void_reason: string | null
  transaction_id: string | null
  authorization_code: string | null
  card_last4: string | null
}

export interface Account { member_id: number; member_name: string; monthly_fee: string; fees: Fees; account_state: AccountState; payments: Payment[] }

// Member portal (CU "Consultar Estado de Cuenta" and "Realizar Pago")
export interface PortalAccount {
  member_id: number
  member_name: string
  dni: string
  joined_on: string
  access: { allowed: boolean; blocks: string[]; warnings: string[] }
  months: Month[]
  activity: string
  monthly_fee: string
  branch: string
  fees: Fees
  account_state: AccountState
  amount_due: string
  payments: Payment[]
}
export interface Card { number: string; holder: string; expiry: string; cvv: string }
export interface PortalPaymentResult {
  transaction_id: string
  authorization_code: string
  amount: string
  card_last4: string
  payments: Payment[]
  account_state: AccountState
}

export interface CheckIn {
  id: number
  at: string
  member_id: number
  member_name: string
  dni: string
  activity: string
  branch: string
  allowed: boolean
  reasons: string[]
  warnings: string[]
  registered_by: string
}

export interface ClassInfo {
  id: number
  activity: Activity
  branch: Branch
  teacher_id: number | null
  teacher_name: string | null
  room: string
  day: string
  start_time: string
  end_time: string
  capacity: number
  enrolled: number
  status: 'scheduled' | 'cancelled' | 'done'
  cancel_reason: string | null
  plan_id: number | null
  plan_name: string | null
}

export interface ClassDetail extends ClassInfo {
  enrollments: { id: number; member_id: number; member_name: string; dni: string; attended: boolean | null }[]
}

export interface Shift { id: number; branch_id: number; weekday: number; start_time: string; end_time: string }

export interface Employee {
  id: number
  first_name: string
  last_name: string
  full_name: string
  dni: string
  job: Role
  branch: Branch
  phone: string | null
  email: string | null
  is_active: boolean
  performance_notes: string | null
  shifts: Shift[]
}

export interface WorkDay {
  id: number
  employee_id: number
  employee_name: string
  branch: string
  day: string
  check_in: string
  check_out: string | null
  hours: number | null
  notes: string | null
  confirmed_at: string | null
  confirmed_by: string | null
}

export interface Task {
  id: number
  title: string
  description: string | null
  branch: string
  assigned_to_id: number
  assigned_to: string
  created_by_id: number
  created_by: string
  due_on: string | null
  status: 'pending' | 'done' | 'supervised'
  done_at: string | null
  supervised_by: string | null
  supervised_at: string | null
  supervision_note: string | null
}

export interface Product {
  id: number
  name: string
  category: 'drink' | 'clothing' | 'supplement' | 'other'
  description: string | null
  price: string
  min_stock: number
  perishable: boolean
  picture_id: number | null
}

export interface StockRow {
  product_id: number
  picture_id: number | null
  product: string
  category: string
  price: string
  min_stock: number
  branch_id: number
  branch: string
  quantity: number
  expires_on: string | null
  low: boolean
  expiring: boolean
}

export interface Movement {
  id: number
  at: string
  kind: 'purchase' | 'sale' | 'transfer_out' | 'transfer_in' | 'adjustment'
  product: string
  branch: string
  quantity: number
  unit_price: string | null
  member_name: string | null
  reference: string | null
  user: string
}

export interface Machine {
  id: number
  code: string
  kind: string
  brand: string | null
  model: string | null
  branch: Branch
  location: string | null
  purchased_on: string | null
  warranty_until: string | null
  next_service_on: string | null
  status: 'operational' | 'under_repair' | 'out_of_service'
  technical_notes: string | null
  open_incidents: number
}

export interface Incident {
  id: number
  machine_id: number
  machine: string
  branch: string
  reported_at: string
  reported_by: string
  description: string
  resolved: boolean
  resolved_at: string | null
  resolution: string | null
}

export interface Maintenance { id: number; machine_id: number; done_on: string; kind: string; description: string; cost: string | null; done_by: string | null }

export interface Notification { id: number; created_at: string; kind: string; title: string; body: string | null; link: string | null; read: boolean }

export interface Message {
  id: number
  created_at: string
  channel: 'whatsapp' | 'email' | 'system'
  audience: string
  subject: string
  body: string
  recipients: { name: string; contact: string }[]
  sent_by: string | null
  status: string
}

export interface UserAccount {
  id: number
  username: string
  full_name: string
  role: Role
  branch_id: number | null
  employee_id: number | null
  is_active: boolean
  must_change_password: boolean
}

export interface AuditEntry { id: number; at: string; user: string | null; action: string; entity: string; entity_id: number | null; detail: Record<string, unknown> | null }

export interface BranchKpis {
  branch_id: number
  branch: string
  active_members: number
  overdue_members: number
  overdue_rate: number
  fee_income: string
  sales_income: string
  checkins: number
  blocked_checkins: number
  class_occupancy: number
  open_incidents: number
  machines_out_of_service: number
}

/** The same figures in the period of the same length that came before. */
export type BranchBefore = Pick<BranchKpis, 'branch_id' | 'fee_income' | 'sales_income' | 'checkins' | 'blocked_checkins' | 'class_occupancy'>

export interface Dashboard {
  since: string
  until: string
  branches: BranchKpis[]
  before: BranchBefore[]
  hourly_checkins: { weekday: number; hour: number; entries: number }[]
  daily_checkins: Record<string, string | number>[]
  income_by_month: { period: string; fees: number; sales: number }[]
  top_products: { product: string; units: number; income: number }[]
  members_by_activity: { branch_id: number; activity: string; members: number }[]
  class_demand: { branch: string; activity: string; weekday: number; start: string; classes: number; enrolled: number; capacity: number }[]
}

export interface SalesHistory {
  count: number
  total: string
  by_method: Record<string, string>
  items: { reference: string; at: string; branch: string; products: string; units: number; member_name: string | null; user: string; method: string | null; total: string }[]
}

export interface Report { kind: string; title: string; subtitle: string; columns: string[]; rows: (string | number)[][]; totals: (string | number)[] | null; emphasis: number[] }

// ---- member portal: other use cases of the actor Alumno (2026 design) ----------------
export interface HealthDeclaration {
  id: number
  submitted_at: string
  valid_until: string
  expired: boolean
  answers: Record<string, boolean>
  flagged: string[]
  details: string | null
  emergency_contact: string
  emergency_phone: string
  signature: string
}
export interface HealthForm { questions: { key: string; text: string }[]; current: HealthDeclaration | null }
export interface PortalPlan {
  member_name: string
  activity: Activity
  branch: Branch
  joined_on: string
  paid_until: string | null
  next_due: string | null
  medical_certificate_until: string | null
  health_declaration_until: string | null
  classes_per_week: number
}
export interface PortalClass {
  id: number
  activity: string
  day: string
  start_time: string
  end_time: string
  room: string
  teacher_name: string | null
  capacity: number
  enrolled: number
  status: 'scheduled' | 'done' | 'cancelled'
  cancel_reason: string | null
  i_am_enrolled: boolean
  can_enroll: boolean
  plan_name: string | null
}
export interface PortalAttendance {
  visits: { at: string; branch: string; allowed: boolean; reasons: string[]; class_name: string | null }[]
  classes: { day: string; start_time: string; activity: string; attended: boolean | null }[]
  visits_this_month: number
  classes_attended: number
  classes_missed: number
}

// ---- branch manager (2026 design, actor Encargado) -------------------------------------
export interface RestockSuggestion { product_id: number; product: string; category: string; quantity: number; min_stock: number; suggested: number }
export interface RestockOrder {
  id: number
  branch_id: number
  branch: string
  supplier: string | null
  notes: string | null
  status: 'requested' | 'received' | 'cancelled'
  created_at: string
  created_by: string
  closed_at: string | null
  closed_by: string | null
  items: { product_id: number; product: string; quantity: number }[]
  units: number
}
export interface LogbookEntry {
  id: number
  at: string
  branch: string
  kind: 'absence' | 'incident' | 'shift_change' | 'other'
  description: string
  employee_name: string | null
  class_label: string | null
  created_by: string
}

// ---- kiosk coupons (TPI 1 2026) ---------------------------------------------------------
export interface Coupon {
  id: number
  code: string
  description: string
  kind: 'percent' | 'amount'
  value: string
  valid_from: string
  valid_until: string
  branch: string | null
  max_uses: number | null
  uses: number
  discounted: string
  active: boolean
  status: 'vigente' | 'programado' | 'vencido' | 'agotado' | 'inactivo'
}
export interface CouponCheck { code: string; description: string; discount: string; total: string }

// ---- class planning (prototype 2026) ------------------------------------------------------
export type Intensity = 'low' | 'medium' | 'high'
export interface Exercise { id: number; name: string; duration_min: number; sets: number; intensity: Intensity; active: boolean }
export interface ClassPlan {
  id: number
  name: string
  teacher_id: number
  teacher_name: string
  updated_at: string
  items: { position: number; exercise_id: number; exercise: string; duration_min: number; sets: number; intensity: Intensity }[]
  total_minutes: number
  upcoming_classes: number
}
