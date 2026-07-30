import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError, api } from '@/api/client'
import type { Asset, MaintenanceSchedule } from '@/api/types'
import { HistoryTimeline } from '@/components/HistoryTimeline'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Alert, EmptyState, LoadingState } from '@/components/ui/Feedback'
import { carSubtitle, formatDate, formatNumber } from '@/lib/format'
import { bySeverity, describeDue, describeInterval } from '@/lib/schedule'
import { useAsync } from '@/lib/useAsync'
import styles from './AssetDetailScreen.module.css'

const HISTORY_PAGE = 10

function Specs({ asset }: { asset: Asset }) {
  const details = asset.car_details
  if (!details) return null

  const rows: [string, string | null][] = [
    ['Year', String(details.year)],
    ['Make', details.make],
    ['Model', details.model],
    ['Plate', details.license_plate],
    ['VIN', details.vin],
    ['Purchased', details.purchase_date ? formatDate(details.purchase_date) : null],
    [
      'Odometer at purchase',
      details.purchase_odometer !== null ? `${formatNumber(details.purchase_odometer)} mi` : null,
    ],
  ]

  return (
    <div className={styles.specs}>
      {rows
        .filter(([, value]) => value)
        .map(([key, value]) => (
          <div key={key} style={{ display: 'contents' }}>
            <span className={styles.specKey}>{key}</span>
            <span className={`${styles.specValue} ${key === 'VIN' ? styles.mono : ''}`}>
              {value}
            </span>
          </div>
        ))}
    </div>
  )
}

function MeterCard({ asset, onUpdated }: { asset: Asset; onUpdated: () => void }) {
  const [value, setValue] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  // Set once the API rejects a lower reading, so the retry can confirm it.
  const [confirmDecrease, setConfirmDecrease] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (value === '') return

    setSaving(true)
    setError(null)
    try {
      await api.assets.setMeterReading(asset.id, Number(value), confirmDecrease)
      setValue('')
      setConfirmDecrease(false)
      onUpdated()
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        // The backend guards against a typo'd reading below the current one.
        // Offer the override rather than making the user hunt for it.
        setConfirmDecrease(true)
        setError(`That is below the current reading. Submit again to record it anyway.`)
      } else {
        setError(caught instanceof ApiError ? caught.message : 'Could not update the odometer.')
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className={styles.meterCard}>
      <div className={styles.meterLabel}>Odometer</div>
      {asset.current_meter_reading === null ? (
        <p className={styles.meterUnit}>Not recorded yet</p>
      ) : (
        <div className={styles.meterValue}>
          <span className={styles.meterNumber}>
            {asset.current_meter_reading.toLocaleString()}
          </span>
          <span className={styles.meterUnit}>{asset.meter_unit}</span>
        </div>
      )}

      <form className={styles.meterForm} onSubmit={submit}>
        <input
          type="number"
          className={styles.meterInput}
          value={value}
          min={0}
          placeholder="New reading"
          aria-label="New odometer reading"
          onChange={(e) => {
            setValue(e.target.value)
            setConfirmDecrease(false)
            setError(null)
          }}
        />
        <Button
          type="submit"
          variant={confirmDecrease ? 'danger' : 'secondary'}
          loading={saving}
          disabled={value === ''}
        >
          {confirmDecrease ? 'Confirm' : 'Update'}
        </Button>
      </form>

      {error && (
        <p style={{ marginTop: 'var(--space-2)', fontSize: '0.82rem', color: 'var(--c-danger)' }}>
          {error}
        </p>
      )}
    </div>
  )
}

function ScheduleRow({ schedule }: { schedule: MaintenanceSchedule }) {
  return (
    <div className={styles.scheduleRow}>
      <div>
        <Link
          to={`/assets/${schedule.asset_id}/schedules/${schedule.id}/edit`}
          className={styles.scheduleName}
        >
          {schedule.service_type.label}
        </Link>
        <div className={styles.scheduleMeta}>{describeInterval(schedule)}</div>
      </div>
      <div className={styles.scheduleRight}>
        <span className={styles.scheduleDue}>{describeDue(schedule)}</span>
        <StatusBadge status={schedule.status} />
        <Link
          to={`/assets/${schedule.asset_id}/schedules/${schedule.id}/complete`}
          className={styles.markDone}
        >
          Mark done
        </Link>
      </div>
    </div>
  )
}

export function AssetDetailScreen() {
  const { assetId } = useParams()
  const navigate = useNavigate()
  const id = Number(assetId)

  const [historyLimit, setHistoryLimit] = useState(HISTORY_PAGE)

  const asset = useAsync(() => api.assets.get(id), [id])
  const schedules = useAsync(() => api.schedules.listForAsset(id), [id])
  // One over the limit, so a full page tells us there is more without a count.
  const records = useAsync(
    () => api.records.listForAsset(id, { limit: historyLimit + 1 }),
    [id, historyLimit],
  )

  function reloadAll() {
    asset.reload()
    schedules.reload()
    records.reload()
  }

  if (asset.loading && !asset.data) return <LoadingState />
  if (asset.error) return <Alert onRetry={asset.reload}>{asset.error}</Alert>
  if (!asset.data) return null

  const car = asset.data
  const sorted = [...(schedules.data ?? [])].sort(bySeverity)
  const loadedRecords = records.data ?? []
  const hasMoreHistory = loadedRecords.length > historyLimit
  const visibleRecords = loadedRecords.slice(0, historyLimit)

  return (
    <>
      <PageHeader
        title={car.name}
        subtitle={
          <>
            {carSubtitle(car.car_details)}
            {!car.active && <> · <span className={styles.archived}>Archived</span></>}
          </>
        }
        back={{ to: '/', label: 'Dashboard' }}
        actions={
          <>
            <Button onClick={() => navigate(`/assets/${id}/edit`)}>Edit</Button>
            <Button variant="primary" onClick={() => navigate(`/assets/${id}/records/new`)}>
              Log maintenance
            </Button>
          </>
        }
      />

      {!car.active && (
        <div className={styles.archivedBanner}>
          <span>This car is archived and doesn't appear on the dashboard.</span>
          <Button size="small" onClick={() => navigate(`/assets/${id}/edit`)}>
            Restore
          </Button>
        </div>
      )}

      <div className={styles.layout}>
        <div>
          <section className={styles.panel}>
            <div className={styles.panelHead}>
              <h2>Maintenance schedules</h2>
              <div className={styles.panelActions}>
                <Button size="small" onClick={() => navigate(`/assets/${id}/schedules/new`)}>
                  Add schedule
                </Button>
              </div>
            </div>

            {schedules.loading && !schedules.data && <LoadingState />}
            {schedules.error && <Alert onRetry={schedules.reload}>{schedules.error}</Alert>}

            {schedules.data && sorted.length === 0 && (
              <EmptyState
                title="No schedules yet"
                body="Schedules track when each service is next due."
              />
            )}

            {sorted.map((schedule) => (
              <ScheduleRow key={schedule.id} schedule={schedule} />
            ))}
          </section>

          <section className={styles.panel}>
            <div className={styles.panelHead}>
              <h2>History</h2>
              <div className={styles.panelActions}>
                <Button size="small" onClick={() => navigate(`/assets/${id}/records/new`)}>
                  Log maintenance
                </Button>
              </div>
            </div>

            {records.loading && !records.data && <LoadingState />}
            {records.error && <Alert onRetry={records.reload}>{records.error}</Alert>}

            {records.data && records.data.length === 0 && (
              <EmptyState
                title="Nothing logged yet"
                body="Services you log will appear here, newest first."
              />
            )}

            {visibleRecords.length > 0 && (
              <>
                <HistoryTimeline
                  assetId={id}
                  records={visibleRecords}
                  meterUnit={car.meter_unit}
                />
                {hasMoreHistory && (
                  <div className={styles.historyFooter}>
                    <Button
                      size="small"
                      onClick={() => setHistoryLimit((limit) => limit + HISTORY_PAGE)}
                    >
                      Show older
                    </Button>
                  </div>
                )}
              </>
            )}
          </section>
        </div>

        <aside>
          <section className={styles.panel}>
            <MeterCard asset={car} onUpdated={reloadAll} />
          </section>

          <section className={styles.panel}>
            <div className={styles.panelHead}>
              <h2>Details</h2>
            </div>
            <Specs asset={car} />
          </section>
        </aside>
      </div>
    </>
  )
}
