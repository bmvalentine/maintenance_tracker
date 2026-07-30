import { Link, useNavigate } from 'react-router'
import { api } from '@/api/client'
import type { AssetDashboard, ScheduleStatus, StatusCounts } from '@/api/types'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Alert, EmptyState, LoadingState } from '@/components/ui/Feedback'
import { carSubtitle, formatDate, pluralize } from '@/lib/format'
import { STATUS_LABEL, describeDue } from '@/lib/schedule'
import { useAsync } from '@/lib/useAsync'
import styles from './DashboardScreen.module.css'

const MAX_VISIBLE_ITEMS = 4

/** Order matters: worst first, matching the backend's severity order. */
const PILL_ORDER: ScheduleStatus[] = ['overdue', 'due_soon', 'unknown', 'ok']

function SummaryPills({ totals }: { totals: StatusCounts }) {
  const shown = PILL_ORDER.filter((status) => totals[status] > 0)
  if (shown.length === 0) return null

  return (
    <div className={styles.summary}>
      {shown.map((status) => (
        <span key={status} className={`${styles.pill} ${styles[`pill${status}`]}`}>
          <span className={styles.pillCount}>{totals[status]}</span>
          {STATUS_LABEL[status].toLowerCase()}
        </span>
      ))}
    </div>
  )
}

function CarCard({ card }: { card: AssetDashboard }) {
  const { asset, status, counts, attention } = card
  const visible = attention.slice(0, MAX_VISIBLE_ITEMS)
  const hidden = attention.length - visible.length

  return (
    <article className={styles.card}>
      <div className={`${styles.accent} ${styles[`accent${status}`]}`} aria-hidden="true" />

      <div className={styles.cardHead}>
        <div>
          <Link to={`/assets/${asset.id}`} className={styles.name}>
            {asset.name}
          </Link>
          <div className={styles.carLine}>{carSubtitle(asset.car_details) ?? 'Asset'}</div>
        </div>
        <div className={styles.badgeSlot}>
          <StatusBadge status={status} />
        </div>
      </div>

      <div className={styles.meter}>
        {asset.current_meter_reading === null ? (
          <span className={styles.meterMissing}>No odometer reading yet</span>
        ) : (
          <>
            <span className={styles.meterValue}>
              {asset.current_meter_reading.toLocaleString()}
            </span>
            <span className={styles.meterUnit}>{asset.meter_unit ?? ''}</span>
          </>
        )}
      </div>

      {attention.length === 0 ? (
        <p className={styles.allClear}>
          {counts.ok > 0
            ? `All ${pluralize(counts.ok, 'schedule')} up to date`
            : 'No schedules tracked yet'}
        </p>
      ) : (
        <div className={styles.attention}>
          {visible.map((schedule) => (
            <div key={schedule.id} className={styles.item}>
              <span
                className={`${styles.dot} ${styles[`dot${schedule.status}`]}`}
                aria-hidden="true"
              />
              <span className={styles.itemLabel}>{schedule.service_type.label}</span>
              <span className={styles.itemDetail}>{describeDue(schedule)}</span>
            </div>
          ))}
          {hidden > 0 && (
            <Link to={`/assets/${asset.id}`} className={styles.more}>
              +{hidden} more needing attention
            </Link>
          )}
        </div>
      )}
    </article>
  )
}

/**
 * Archived cars are absent from the dashboard payload by design, so they get a
 * quiet list of their own. Without it, archiving a car would leave no route back
 * to the page that can restore it.
 */
function ArchivedCars() {
  const { data } = useAsync(() => api.assets.list(true))
  const archived = (data ?? []).filter((asset) => !asset.active)
  if (archived.length === 0) return null

  return (
    <section className={styles.archived}>
      <h2 className={styles.archivedHead}>Archived</h2>
      <div className={styles.archivedList}>
        {archived.map((asset) => (
          <Link key={asset.id} to={`/assets/${asset.id}`} className={styles.archivedLink}>
            {asset.name}
            {asset.car_details && ` · ${carSubtitle(asset.car_details)}`}
          </Link>
        ))}
      </div>
    </section>
  )
}

export function DashboardScreen() {
  const navigate = useNavigate()
  const { data, error, loading, reload } = useAsync(() => api.dashboard.get())

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={data ? `As of ${formatDate(data.generated_on)}` : undefined}
        actions={
          <Button variant="primary" onClick={() => navigate('/assets/new')}>
            Add car
          </Button>
        }
      />

      {loading && !data && <LoadingState />}

      {error && (
        <Alert onRetry={reload}>{error}</Alert>
      )}

      {data && data.assets.length === 0 && (
        <EmptyState
          title="No cars yet"
          body="Add your first car to start tracking its maintenance history and upcoming service."
          action={
            <Button variant="primary" onClick={() => navigate('/assets/new')}>
              Add car
            </Button>
          }
        />
      )}

      {data && data.assets.length > 0 && (
        <>
          <SummaryPills totals={data.totals} />
          <div className={styles.grid}>
            {data.assets.map((card) => (
              <CarCard key={card.asset.id} card={card} />
            ))}
          </div>
        </>
      )}

      {data && <ArchivedCars />}
    </>
  )
}
