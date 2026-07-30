import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { api } from '@/api/client'
import type { AssetSpend } from '@/api/types'
import { PageHeader } from '@/components/PageHeader'
import { Alert, EmptyState, LoadingState } from '@/components/ui/Feedback'
import { carSubtitle, formatDate, formatMoney, pluralize } from '@/lib/format'
import { useAsync } from '@/lib/useAsync'
import styles from './ReportsScreen.module.css'

type PresetId = 'all' | 'ytd' | 'twelve' | 'custom'

interface Range {
  start: string
  end: string
}

const EMPTY: Range = { start: '', end: '' }

function isoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

function presetRange(preset: PresetId): Range {
  const today = new Date()
  if (preset === 'ytd') {
    return { start: `${today.getFullYear()}-01-01`, end: isoDate(today) }
  }
  if (preset === 'twelve') {
    const from = new Date(today)
    from.setFullYear(from.getFullYear() - 1)
    return { start: isoDate(from), end: isoDate(today) }
  }
  return EMPTY
}

const PRESETS: { id: PresetId; label: string }[] = [
  { id: 'all', label: 'All time' },
  { id: 'ytd', label: 'Year to date' },
  { id: 'twelve', label: 'Last 12 months' },
  { id: 'custom', label: 'Custom' },
]

function SpendRow({ row, largest }: { row: AssetSpend; largest: number }) {
  const amount = Number.parseFloat(row.total)
  // Relative to the biggest spender rather than the total, so the leader always
  // fills the row and the comparison between cars stays legible.
  const width = largest > 0 ? Math.max((amount / largest) * 100, amount > 0 ? 1 : 0) : 0

  return (
    <div className={styles.row}>
      <div>
        <Link to={`/assets/${row.asset.id}`} className={styles.carName}>
          {row.asset.name}
        </Link>
        <div className={styles.carSub}>{carSubtitle(row.asset.car_details)}</div>
      </div>
      <div className={styles.count}>
        {row.record_count === 0 ? 'No services' : pluralize(row.record_count, 'service')}
      </div>
      <div className={`${styles.amount} ${amount === 0 ? styles.amountZero : ''}`}>
        {formatMoney(row.total)}
      </div>
      {width > 0 && <div className={styles.bar} style={{ width: `${width}%` }} />}
    </div>
  )
}

export function ReportsScreen() {
  const [preset, setPreset] = useState<PresetId>('all')
  const [range, setRange] = useState<Range>(EMPTY)

  const { data, error, loading, reload } = useAsync(
    () => api.reports.spend(range.start || undefined, range.end || undefined),
    [range.start, range.end],
  )

  function choosePreset(next: PresetId) {
    setPreset(next)
    // Custom keeps whatever is already in the boxes so switching to it doesn't
    // wipe a range the user is part-way through typing.
    if (next !== 'custom') setRange(presetRange(next))
  }

  function changeDate(field: keyof Range, value: string) {
    setPreset('custom')
    setRange((current) => ({ ...current, [field]: value }))
  }

  const largest = useMemo(
    () => Math.max(0, ...(data?.assets ?? []).map((row) => Number.parseFloat(row.total))),
    [data],
  )

  const windowLabel =
    !range.start && !range.end
      ? 'all time'
      : range.start && range.end
        ? `${formatDate(range.start)} – ${formatDate(range.end)}`
        : range.start
          ? `since ${formatDate(range.start)}`
          : `up to ${formatDate(range.end)}`

  return (
    <>
      <PageHeader
        title="Reports"
        subtitle="What you've spent out of pocket. Warranty, recall and goodwill work is excluded."
      />

      <div className={styles.controls}>
        <div className={styles.presets}>
          {PRESETS.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`${styles.preset} ${preset === option.id ? styles.presetActive : ''}`}
              onClick={() => choosePreset(option.id)}
            >
              {option.label}
            </button>
          ))}
        </div>

        <div className={styles.dates}>
          <label className={styles.dateField}>
            <span className={styles.dateLabel}>From</span>
            <input
              type="date"
              className={styles.dateInput}
              value={range.start}
              max={range.end || undefined}
              onChange={(e) => changeDate('start', e.target.value)}
            />
          </label>
          <label className={styles.dateField}>
            <span className={styles.dateLabel}>To</span>
            <input
              type="date"
              className={styles.dateInput}
              value={range.end}
              min={range.start || undefined}
              onChange={(e) => changeDate('end', e.target.value)}
            />
          </label>
        </div>
      </div>

      {loading && !data && <LoadingState />}
      {error && <Alert onRetry={reload}>{error}</Alert>}

      {data && (
        <>
          <div className={styles.headline}>
            <div className={styles.headlineLabel}>Out of pocket</div>
            <div className={styles.headlineValue}>{formatMoney(data.total)}</div>
            <div className={styles.headlineNote}>
              {data.record_count === 0
                ? `No out-of-pocket services in ${windowLabel}`
                : `Across ${pluralize(data.record_count, 'service')} · ${windowLabel}`}
            </div>
          </div>

          {data.assets.length === 0 ? (
            <EmptyState
              title="Nothing to report yet"
              body="Add a car and log a service to see where the money goes."
            />
          ) : (
            <div className={styles.table}>
              {data.assets.map((row) => (
                <SpendRow key={row.asset.id} row={row} largest={largest} />
              ))}
            </div>
          )}
        </>
      )}
    </>
  )
}
