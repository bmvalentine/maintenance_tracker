import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { Button } from './Button'
import styles from './ConfirmDialog.module.css'

interface ConfirmDialogProps {
  open: boolean
  title: string
  message: ReactNode
  confirmLabel: string
  variant?: 'primary' | 'danger'
  loading?: boolean
  error?: string | null
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  variant = 'danger',
  loading = false,
  error,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const ref = useRef<HTMLDialogElement>(null)

  // Read through refs so the listener below can stay subscribed for the life of
  // the dialog instead of being torn down on every render.
  const onCancelRef = useRef(onCancel)
  onCancelRef.current = onCancel
  const loadingRef = useRef(loading)
  loadingRef.current = loading

  // showModal is what gives us the focus trap, backdrop, and Esc handling, and
  // it can only be driven imperatively.
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return

    function handleCancel(event: Event) {
      // Esc would close the dialog behind React's back, leaving `open` stuck at
      // true so it could never be reopened. Block the native close and let the
      // parent's state drive it instead.
      event.preventDefault()
      if (!loadingRef.current) onCancelRef.current()
    }

    dialog.addEventListener('cancel', handleCancel)
    return () => dialog.removeEventListener('cancel', handleCancel)
  }, [])

  return (
    <dialog ref={ref} className={styles.dialog} aria-labelledby="confirm-title">
      <div className={styles.body}>
        <h2 className={styles.title} id="confirm-title">
          {title}
        </h2>
        <div className={styles.message}>{message}</div>
        {error && <p className={styles.error}>{error}</p>}
      </div>
      <div className={styles.actions}>
        <Button onClick={onCancel} disabled={loading}>
          Cancel
        </Button>
        <Button variant={variant} onClick={onConfirm} loading={loading}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  )
}
