import { Link } from 'react-router'
import type { MaintenanceRecord, MeterUnit } from '@/api/types'
import { COVERAGE_LABEL, coveredBySomeoneElse } from '@/lib/coverage'
import { formatDate, formatMeter, formatMoney } from '@/lib/format'
import styles from './HistoryTimeline.module.css'

interface HistoryTimelineProps {
  assetId: number
  records: MaintenanceRecord[]
  meterUnit: MeterUnit | null
}

function Entry({ assetId, record, meterUnit }: { assetId: number; record: MaintenanceRecord; meterUnit: MeterUnit | null }) {
  const covered = coveredBySomeoneElse(record.coverage_type)
  // Striking out a zero says nothing. The strike is there to show a real price
  // that someone else absorbed, so a no-charge job just reads as $0.00.
  const struckThrough = covered && Number.parseFloat(record.total_cost) > 0
  const meta = [
    record.meter_reading !== null ? formatMeter(record.meter_reading, meterUnit) : null,
    record.provider,
    record.campaign_or_ro_number,
  ].filter(Boolean)

  return (
    <div className={styles.entry}>
      <div className={styles.date}>{formatDate(record.service_date)}</div>

      <div className={styles.main}>
        <div className={styles.service}>{record.service_type.label}</div>
        {meta.length > 0 && <div className={styles.meta}>{meta.join(' · ')}</div>}
        {record.notes && <div className={styles.notes}>{record.notes}</div>}
      </div>

      <div className={styles.right}>
        <span
          className={`${styles.cost} ${covered ? styles.costMuted : ''} ${
            struckThrough ? styles.costStruck : ''
          }`}
        >
          {formatMoney(record.total_cost)}
        </span>
        {record.coverage_type !== 'out_of_pocket' && (
          <span className={styles.coverage}>{COVERAGE_LABEL[record.coverage_type]}</span>
        )}
        <Link to={`/assets/${assetId}/records/${record.id}/edit`} className={styles.edit}>
          Edit
        </Link>
      </div>
    </div>
  )
}

export function HistoryTimeline({ assetId, records, meterUnit }: HistoryTimelineProps) {
  return (
    <div className={styles.list}>
      {records.map((record) => (
        <Entry key={record.id} assetId={assetId} record={record} meterUnit={meterUnit} />
      ))}
    </div>
  )
}
