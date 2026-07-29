import type { MaintenanceSchedule, ScheduleStatus } from '@/api/types'
import { describeDays, formatDate, formatNumber } from './format'

export const STATUS_LABEL: Record<ScheduleStatus, string> = {
  overdue: 'Overdue',
  due_soon: 'Due soon',
  ok: 'OK',
  unknown: 'Needs baseline',
}

/** Worst-first, matching the backend's severity order. */
const SEVERITY: ScheduleStatus[] = ['overdue', 'due_soon', 'unknown', 'ok']

export function statusRank(status: ScheduleStatus): number {
  return SEVERITY.indexOf(status)
}

export function bySeverity(a: MaintenanceSchedule, b: MaintenanceSchedule): number {
  const diff = statusRank(a.status) - statusRank(b.status)
  if (diff !== 0) return diff
  return a.service_type.label.localeCompare(b.service_type.label)
}

export function worstStatus(schedules: MaintenanceSchedule[]): ScheduleStatus {
  return schedules.reduce<ScheduleStatus>(
    (worst, s) => (statusRank(s.status) < statusRank(worst) ? s.status : worst),
    'ok',
  )
}

export function countByStatus(
  schedules: MaintenanceSchedule[],
): Record<ScheduleStatus, number> {
  const counts: Record<ScheduleStatus, number> = { ok: 0, due_soon: 0, overdue: 0, unknown: 0 }
  for (const s of schedules) counts[s.status] += 1
  return counts
}

/**
 * A one-line plain-English answer to "when is this due?".
 *
 * A `whichever_first` schedule has two due points and whichever is nearer is the
 * one that matters, so the wording leads with that rather than listing both.
 */
export function describeDue(schedule: MaintenanceSchedule): string {
  const { status, meter_remaining, days_remaining, next_due_meter_reading, next_due_date } =
    schedule

  if (status === 'unknown') {
    return 'No last-performed date or reading yet'
  }

  const parts: string[] = []

  if (meter_remaining !== null) {
    parts.push(
      meter_remaining < 0
        ? `${formatNumber(Math.abs(meter_remaining))} over`
        : `${formatNumber(meter_remaining)} to go`,
    )
  } else if (next_due_meter_reading !== null) {
    parts.push(`at ${formatNumber(next_due_meter_reading)}`)
  }

  if (days_remaining !== null) {
    const relative = describeDays(days_remaining)
    parts.push(days_remaining < 0 ? `due ${relative}` : `due ${relative}`)
  } else if (next_due_date !== null) {
    parts.push(`on ${formatDate(next_due_date)}`)
  }

  return parts.join(' · ') || 'Scheduled'
}

export function describeInterval(schedule: MaintenanceSchedule): string {
  const { interval_meter, interval_days, due_rule } = schedule
  const meter = interval_meter ? `${formatNumber(interval_meter)} mi` : null
  const time = interval_days ? describeInternalDays(interval_days) : null

  if (due_rule === 'meter_only') return `Every ${meter}`
  if (due_rule === 'time_only') return `Every ${time}`
  return `Every ${meter} or ${time}, whichever comes first`
}

function describeInternalDays(days: number): string {
  if (days % 365 === 0) {
    const years = days / 365
    return years === 1 ? 'year' : `${years} years`
  }
  if (days % 30 === 0) {
    const months = days / 30
    return months === 1 ? 'month' : `${months} months`
  }
  return `${days} days`
}
