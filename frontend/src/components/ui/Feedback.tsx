import type { ReactNode } from 'react'
import styles from './Feedback.module.css'

export function Alert({
  tone = 'error',
  onRetry,
  children,
}: {
  tone?: 'error' | 'info' | 'success'
  onRetry?: () => void
  children: ReactNode
}) {
  const toneClass =
    tone === 'error'
      ? styles.alertError
      : tone === 'success'
        ? styles.alertSuccess
        : styles.alertInfo

  return (
    <div className={`${styles.alert} ${toneClass}`} role={tone === 'error' ? 'alert' : 'status'}>
      <span className={styles.alertBody}>{children}</span>
      {onRetry && (
        <button type="button" className={styles.retry} onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className={styles.center} role="status">
      <span className={styles.spinner} aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string
  body?: string
  action?: ReactNode
}) {
  return (
    <div className={styles.center}>
      <p className={styles.emptyTitle}>{title}</p>
      {body && <p className={styles.emptyBody}>{body}</p>}
      {action}
    </div>
  )
}
