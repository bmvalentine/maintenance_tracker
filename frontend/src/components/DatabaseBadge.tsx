import { useEffect, useState } from 'react'
import { api } from '@/api/client'
import type { SystemInfo } from '@/api/types'
import styles from './DatabaseBadge.module.css'

/**
 * Warns when the app is pointed at a scratch database rather than the real one.
 *
 * Nothing is shown in the normal case on purpose: a badge you see every day
 * stops registering, and then it fails to register on the day it matters.
 */
export function DatabaseBadge({ standalone = false }: { standalone?: boolean }) {
  const [info, setInfo] = useState<SystemInfo | null>(null)

  useEffect(() => {
    let current = true
    api.system
      .info()
      .then((result) => {
        if (current) setInfo(result)
      })
      // A failure here must never break the page it sits on; the server log
      // still says which database is open.
      .catch(() => {})
    return () => {
      current = false
    }
  }, [])

  if (!info || info.is_default_database) return null

  return (
    <span
      className={`${styles.badge} ${standalone ? styles.standalone : ''}`}
      title={`Using the ${info.database_name} directory instead of the usual one. Its cars, history and accounts are separate.`}
    >
      <span className={styles.dot} aria-hidden="true" />
      <span className={styles.label}>Scratch database:</span>
      <span className={styles.name}>{info.database_name}</span>
    </span>
  )
}
