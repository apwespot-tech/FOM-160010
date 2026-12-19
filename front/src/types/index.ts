export interface User {
  id: number
  email: string
  display_name: string
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
}

export interface Car {
  id: number
  make: string
  model: string
  year: number
  vin: string | null
  plate_number: string | null
  nickname: string | null
  body_type: string | null
  fuel_type: string
  transmission: string | null
  engine_volume_l: number | null
  power_hp: number | null
  tank_capacity_l: number | null
  color: string | null
  current_odometer_km: number | null
  current_odometer_date: string | null
  history_started_at: string | null
  created_at: string
}

export type OdometerSource = 'initial' | 'manual' | 'fuel' | 'maintenance'

export interface OdometerCorrection {
  id: number
  old_value_km: number
  new_value_km: number
  reason: string
  corrected_at: string
}

export interface LinkedEntry {
  kind: 'fuel' | 'maintenance'
  id: number
  title: string
}

export interface OdometerReading {
  id: number
  car_id: number
  reading_date: string
  value_km: number
  source: OdometerSource
  note: string | null
  created_at: string
  updated_at: string
  linked_entry: LinkedEntry | null
  corrections: OdometerCorrection[]
}

export interface FuelEntry {
  id: number
  car_id: number
  odometer_reading_id: number
  reading_date: string
  odometer_km: number
  volume_l: number
  total_cost: number
  price_per_l: number | null
  is_full_tank: boolean
  fuel_type: string | null
  station: string | null
  note: string | null
  created_at: string
}

export interface ConsumptionSegment {
  start_fuel_id: number
  end_fuel_id: number
  start_date: string
  end_date: string
  start_odometer_km: number
  end_odometer_km: number
  distance_km: number
  volume_l: number
  cost: number
  l_per_100km: number
  cost_per_km: number
}

export interface Consumption {
  average_l_per_100km: number | null
  latest_l_per_100km: number | null
  average_cost_per_km: number | null
  segment_count: number
  segments: ConsumptionSegment[]
  reason: string | null
  assumptions: string[]
}

export type ExpenseCategory =
  | 'fuel'
  | 'maintenance'
  | 'repair'
  | 'insurance'
  | 'tax'
  | 'fine'
  | 'parking'
  | 'wash'
  | 'other'

export interface Expense {
  id: number
  car_id: number
  expense_date: string
  category: ExpenseCategory
  amount: number
  note: string | null
  source_type: 'manual' | 'fuel' | 'maintenance'
  source_id: number | null
  is_editable: boolean
  created_at: string
}

export interface MaintenanceRule {
  id: number
  car_id: number
  title: string
  description: string | null
  interval_km: number | null
  interval_months: number | null
  baseline_date: string
  baseline_odometer_km: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface MaintenanceRecord {
  id: number
  car_id: number
  maintenance_rule_id: number | null
  rule_title: string | null
  reading_date: string
  odometer_km: number
  title: string
  works: string
  note: string | null
  cost: number | null
  expense_id: number | null
  odometer_reading_id: number
  created_at: string
  updated_at: string
}

export type ScheduleStatus = 'overdue' | 'due' | 'soon' | 'ok'

export interface MileageTrigger {
  due_km: number
  remaining_km: number
  progress_percent: number
  status: ScheduleStatus
  forecast_due_date: string | null
}

export interface TimeTrigger {
  due_date: string
  remaining_days: number
  progress_percent: number
  status: ScheduleStatus
}

export interface ScheduleItem {
  rule_id: number
  car_id: number
  car_name: string
  title: string
  description: string | null
  is_active: boolean
  anchor_date: string
  anchor_odometer_km: number
  current_odometer_km: number
  interval_km: number | null
  interval_months: number | null
  mileage: MileageTrigger | null
  time: TimeTrigger | null
  status: ScheduleStatus
  primary_trigger: 'mileage' | 'time' | null
  effective_due_date: string | null
  progress_percent: number
  min_remaining_fraction: number
}

export interface DashboardTotals {
  total: number
  previous_total: number | null
  delta_percent: number | null
}

export interface CategoryTotal {
  category: ExpenseCategory
  amount: number
  share_percent: number
}

export interface MonthlyTotal {
  month: string
  label: string
  total: number
  fuel: number
  maintenance: number
  repair: number
  other: number
}

export interface DashboardMetrics {
  distance_km: number
  cost_per_km: number | null
  cost_per_day: number | null
  fuel_liters: number
  fillup_count: number
  maintenance_count: number
  average_consumption_l_per_100km: number | null
  latest_consumption_l_per_100km: number | null
  previous_distance_km: number | null
}

export interface Dashboard {
  period: { from_date: string; to_date: string; days: number }
  totals: DashboardTotals
  by_category: CategoryTotal[]
  monthly: MonthlyTotal[]
  metrics: DashboardMetrics
  upcoming: ScheduleItem[]
}

export interface ApiWarning {
  code: string
  message: string
}

export interface ApiErrorEnvelope {
  error: {
    code: string
    message: string
    details: unknown
  }
}
