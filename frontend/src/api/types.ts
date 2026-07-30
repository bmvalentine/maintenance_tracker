/**
 * Mirrors the Pydantic schemas in backend/app/schemas.
 *
 * Money is a string, not a number: the backend serializes Decimal to preserve
 * exact cents, and parsing it into a float here would undo that.
 */

export type AssetType = 'car'
export type MeterUnit = 'miles'

export type CoverageType =
  | 'out_of_pocket'
  | 'manufacturer_warranty'
  | 'recall'
  | 'goodwill'
  | 'other'

export type DueRule = 'whichever_first' | 'meter_only' | 'time_only'
export type ScheduleStatus = 'ok' | 'due_soon' | 'overdue' | 'unknown'

/** Coverage types where someone other than us paid (§5.2 excludes these from spend). */
export const COVERED_BY_OTHERS: readonly CoverageType[] = [
  'manufacturer_warranty',
  'recall',
  'goodwill',
]

export interface User {
  id: number
  username: string
  display_name: string
}

export interface UserSummary {
  id: number
  display_name: string
}

export interface ServiceType {
  id: number
  key: string
  label: string
  is_builtin: boolean
  active: boolean
  sort_order: number
}

export interface CarDetails {
  year: number
  make: string
  model: string
  vin: string | null
  license_plate: string | null
  purchase_date: string | null
  purchase_odometer: number | null
}

export interface Asset {
  id: number
  type: AssetType
  name: string
  active: boolean
  notes: string | null
  current_meter_reading: number | null
  meter_unit: MeterUnit | null
  car_details: CarDetails | null
  created_at: string
  updated_at: string
}

export interface MaintenanceRecord {
  id: number
  asset_id: number
  service_date: string
  meter_reading: number | null
  service_type: ServiceType
  provider: string | null
  coverage_type: CoverageType
  total_cost: string
  campaign_or_ro_number: string | null
  notes: string | null
  created_by: UserSummary
  created_at: string
  updated_at: string
}

export interface MaintenanceSchedule {
  id: number
  asset_id: number
  service_type: ServiceType
  interval_meter: number | null
  interval_days: number | null
  due_rule: DueRule
  active: boolean
  last_performed_record_id: number | null
  manual_link: boolean
  last_performed_date: string | null
  last_performed_meter_reading: number | null
  next_due_meter_reading: number | null
  next_due_date: string | null
  status: ScheduleStatus
  meter_remaining: number | null
  days_remaining: number | null
  created_at: string
  updated_at: string
}

export interface StatusCounts {
  ok: number
  due_soon: number
  overdue: number
  unknown: number
}

export interface AssetDashboard {
  asset: Asset
  /** Worst status among the car's active schedules. */
  status: ScheduleStatus
  counts: StatusCounts
  /** Only schedules needing attention, worst first. Healthy ones are in `counts`. */
  attention: MaintenanceSchedule[]
}

export interface Dashboard {
  generated_on: string
  totals: StatusCounts
  assets: AssetDashboard[]
}

export interface SystemInfo {
  /** Directory name, e.g. "data" or "data-dev". Never the full path. */
  database_name: string
  is_default_database: boolean
}

export interface AssetSpend {
  asset: Asset
  /** Exact decimal string, like every other money value. */
  total: string
  record_count: number
}

export interface SpendReport {
  start_date: string | null
  end_date: string | null
  total: string
  record_count: number
  assets: AssetSpend[]
}

/** Counts of what a restore put back, keyed by table name. */
export interface RestoreResult {
  restored: Record<string, number>
}

export interface ScheduleTemplate {
  service_type_id: number
  service_type_key: string
  service_type_label: string
  interval_meter: number | null
  interval_days: number | null
  due_rule: DueRule
}

// ---------------------------------------------------------------- write shapes

export interface CarDetailsInput {
  year: number
  make: string
  model: string
  vin?: string | null
  license_plate?: string | null
  purchase_date?: string | null
  purchase_odometer?: number | null
}

export interface ScheduleInput {
  service_type_id: number
  interval_meter?: number | null
  interval_days?: number | null
  due_rule: DueRule
  last_performed_date?: string | null
  last_performed_meter_reading?: number | null
}

export interface AssetCreateInput {
  type?: AssetType
  name: string
  notes?: string | null
  current_meter_reading?: number | null
  car_details: CarDetailsInput
  /** Omit to accept the built-in templates; pass a list to override them. */
  schedules?: ScheduleInput[]
}

export interface AssetUpdateInput {
  name?: string
  notes?: string | null
  active?: boolean
  car_details?: Partial<CarDetailsInput>
}

export interface RecordInput {
  service_date: string
  meter_reading?: number | null
  service_type_id: number
  provider?: string | null
  coverage_type: CoverageType
  total_cost: string
  campaign_or_ro_number?: string | null
  notes?: string | null
}

export interface ScheduleUpdateInput {
  interval_meter?: number | null
  interval_days?: number | null
  due_rule?: DueRule
  last_performed_date?: string | null
  last_performed_meter_reading?: number | null
  last_performed_record_id?: number | null
  active?: boolean
}

export interface ScheduleCompleteInput {
  service_date: string
  meter_reading?: number | null
  provider?: string | null
  coverage_type: CoverageType
  total_cost: string
  campaign_or_ro_number?: string | null
  notes?: string | null
}

export interface RecordFilters {
  service_type_id?: number
  coverage_type?: CoverageType
  start_date?: string
  end_date?: string
  limit?: number
  offset?: number
}
