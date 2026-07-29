import type { MeterUnit } from '@/api/types'

const UNIT_LABEL: Record<MeterUnit, string> = { miles: 'mi' }

/**
 * Parse a date-only string (`2026-07-01`) as local midnight.
 *
 * `new Date('2026-07-01')` is specified to parse as *UTC* midnight, which in any
 * negative-offset timezone renders as the previous day. Service dates carry no
 * timezone, so they must be built from parts instead.
 */
export function parseDateOnly(value: string): Date {
  const parts = value.split('-').map(Number)
  if (parts.length !== 3 || parts.some(Number.isNaN)) {
    throw new Error(`Expected a YYYY-MM-DD date, got "${value}"`)
  }
  const [year, month, day] = parts as [number, number, number]
  return new Date(year, month - 1, day)
}

export function formatDate(value: string | null): string {
  if (!value) return '—'
  return parseDateOnly(value).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

/** For created_at / updated_at, which are full UTC timestamps rather than dates. */
export function formatTimestamp(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function todayAsDateOnly(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${day}`
}

const MONEY = new Intl.NumberFormat(undefined, {
  style: 'currency',
  currency: 'USD',
})

/** Costs arrive as exact decimal strings; only widen to a number for display. */
export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const amount = typeof value === 'number' ? value : Number.parseFloat(value)
  return Number.isNaN(amount) ? '—' : MONEY.format(amount)
}

export function formatMeter(value: number | null, unit: MeterUnit | null): string {
  if (value === null) return '—'
  const suffix = unit ? ` ${UNIT_LABEL[unit] ?? unit}` : ''
  return `${value.toLocaleString()}${suffix}`
}

export function formatNumber(value: number | null): string {
  return value === null ? '—' : value.toLocaleString()
}

/** "in 3 months" / "2 weeks ago", for how far off a due date is. */
export function describeDays(days: number | null): string | null {
  if (days === null) return null
  if (days === 0) return 'today'
  const abs = Math.abs(days)
  const unit: [number, Intl.RelativeTimeFormatUnit] =
    abs >= 365 ? [365, 'year'] : abs >= 30 ? [30, 'month'] : abs >= 7 ? [7, 'week'] : [1, 'day']
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' })
  return rtf.format(Math.round(days / unit[0]), unit[1])
}

export function carSubtitle(
  details: { year: number; make: string; model: string } | null,
): string | null {
  return details ? `${details.year} ${details.make} ${details.model}` : null
}

export function pluralize(count: number, singular: string, plural = `${singular}s`): string {
  return `${count.toLocaleString()} ${count === 1 ? singular : plural}`
}
