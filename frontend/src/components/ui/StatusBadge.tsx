import type { ScheduleStatus } from '@/api/types'
import { STATUS_LABEL } from '@/lib/schedule'
import styles from './StatusBadge.module.css'

/**
 * Status is conveyed by label as well as colour, so it survives greyscale and
 * colour-blindness rather than relying on the red/amber/green hue alone.
 */
export function StatusBadge({ status }: { status: ScheduleStatus }) {
  return (
    <span className={`${styles.badge} ${styles[status]}`}>
      <span className={styles.dot} aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  )
}
