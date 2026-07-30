import { useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, DOWNLOAD_URLS, api } from '@/api/client'
import { useAuth } from '@/auth/useAuth'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { PasswordField, TextField } from '@/components/ui/Field'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import { useAsync } from '@/lib/useAsync'
import styles from './SettingsScreen.module.css'

function ProfileSection() {
  const { user, setUser } = useAuth()
  const [displayName, setDisplayName] = useState(user?.display_name ?? '')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    setMessage(null)
    try {
      setUser(await api.auth.updateDisplayName(displayName.trim()))
      setMessage('Display name updated.')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save that.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className={styles.section}>
      <div className={styles.sectionHead}>
        <h2>Your profile</h2>
        <p className={styles.sectionNote}>
          Signed in as <strong>{user?.username}</strong>. Your display name is what shows against
          the services you log.
        </p>
      </div>

      {error && <Alert>{error}</Alert>}
      {message && <Alert tone="success">{message}</Alert>}

      <form onSubmit={submit}>
        <div className={styles.formGrid}>
          <TextField
            label="Display name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            required
          />
        </div>
        <div className={styles.formActions}>
          <Button
            type="submit"
            variant="primary"
            loading={saving}
            disabled={displayName.trim() === '' || displayName.trim() === user?.display_name}
          >
            Save
          </Button>
        </div>
      </form>
    </section>
  )
}

function PasswordSection() {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const mismatch = confirm !== '' && next !== confirm

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mismatch) return

    setSaving(true)
    setError(null)
    setMessage(null)
    try {
      await api.auth.changePassword(current, next)
      setCurrent('')
      setNext('')
      setConfirm('')
      setMessage('Password changed.')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not change the password.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className={styles.section}>
      <div className={styles.sectionHead}>
        <h2>Password</h2>
      </div>

      {error && <Alert>{error}</Alert>}
      {message && <Alert tone="success">{message}</Alert>}

      <form onSubmit={submit}>
        <div className={styles.formGrid}>
          <PasswordField
            label="Current password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            required
          />
          <PasswordField
            label="New password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            required
          />
          <PasswordField
            label="Confirm new password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            error={mismatch ? "These don't match" : undefined}
            required
          />
        </div>
        <div className={styles.formActions}>
          <Button
            type="submit"
            variant="primary"
            loading={saving}
            disabled={!current || !next || mismatch}
          >
            Change password
          </Button>
        </div>
      </form>
    </section>
  )
}

function UsersSection() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useAsync(() => api.auth.users())

  return (
    <section className={styles.section}>
      <div className={styles.sectionHead}>
        <h2>Accounts</h2>
        <p className={styles.sectionNote}>
          Everything is shared between these accounts; neither owns a particular car.
        </p>
      </div>

      {loading && !data && <LoadingState />}
      {error && <Alert onRetry={reload}>{error}</Alert>}

      {(data ?? []).map((account) => (
        <div key={account.id} className={styles.row}>
          <div className={styles.rowText}>
            <div className={styles.rowTitle}>
              {account.display_name}
              {account.id === user?.id && <span className={styles.you}>You</span>}
            </div>
            <div className={styles.rowNote}>{account.username}</div>
          </div>
        </div>
      ))}
    </section>
  )
}

function DatabaseSection() {
  const { data, error, loading, reload } = useAsync(() => api.system.info())

  return (
    <section className={styles.section}>
      <div className={styles.sectionHead}>
        <h2>Database</h2>
        <p className={styles.sectionNote}>
          Which set of data you're working with. Set <code>MT_DATA_DIR</code> to point the app at
          a scratch copy instead; see the README.
        </p>
      </div>

      {loading && !data && <LoadingState />}
      {error && <Alert onRetry={reload}>{error}</Alert>}

      {data && (
        <div className={styles.row}>
          <div className={styles.rowText}>
            <div className={styles.rowTitle}>
              <code>{data.database_name}</code>
              {!data.is_default_database && <span className={styles.scratch}>Scratch</span>}
            </div>
            <div className={styles.rowNote}>
              {data.is_default_database
                ? 'Your real data. This is the default.'
                : 'A separate copy — its cars, history and accounts are not the real ones.'}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

function ExportSection() {
  return (
    <section className={styles.section}>
      <div className={styles.sectionHead}>
        <h2>Export</h2>
      </div>

      <div className={styles.row}>
        <div className={styles.rowText}>
          <div className={styles.rowTitle}>Full backup (JSON)</div>
          <div className={styles.rowNote}>
            Everything, including password hashes, so a restore is immediately usable. Keep it as
            safe as the database itself.
          </div>
        </div>
        <div className={styles.rowAction}>
          <a className={styles.downloadButton} href={DOWNLOAD_URLS.backup} download>
            Download
          </a>
        </div>
      </div>

      <div className={styles.row}>
        <div className={styles.rowText}>
          <div className={styles.rowTitle}>Service history (CSV)</div>
          <div className={styles.rowNote}>
            One row per service, for a spreadsheet. Not used for restoring.
          </div>
        </div>
        <div className={styles.rowAction}>
          <a className={styles.downloadButton} href={DOWNLOAD_URLS.recordsCsv} download>
            Download
          </a>
        </div>
      </div>
    </section>
  )
}

function RestoreSection() {
  const navigate = useNavigate()
  const fileInput = useRef<HTMLInputElement>(null)

  const [payload, setPayload] = useState<unknown>(null)
  const [fileName, setFileName] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [restoring, setRestoring] = useState(false)

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    setError(null)
    setPayload(null)
    setFileName(file?.name ?? null)
    if (!file) return

    const reader = new FileReader()
    reader.onload = () => {
      try {
        setPayload(JSON.parse(String(reader.result)))
      } catch {
        setError("That file isn't valid JSON.")
      }
    }
    reader.onerror = () => setError('Could not read that file.')
    reader.readAsText(file)
  }

  async function restore() {
    setRestoring(true)
    setError(null)
    try {
      await api.transfer.restore(payload)
      // The restore replaced the user table, so the session is gone. Send them
      // to sign in rather than letting the next request fail on its own.
      navigate('/login', { replace: true })
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'The restore failed.')
      setRestoring(false)
      setConfirming(false)
    }
  }

  const summary = (() => {
    if (!payload || typeof payload !== 'object') return null
    const data = payload as Record<string, unknown>
    const counts = [
      ['Cars', data.assets],
      ['Services', data.maintenance_records],
      ['Schedules', data.maintenance_schedules],
      ['Accounts', data.users],
    ] as const
    return counts
      .filter(([, rows]) => Array.isArray(rows))
      .map(([label, rows]) => `${label}: ${(rows as unknown[]).length}`)
  })()

  return (
    <section className={`${styles.section} ${styles.danger}`}>
      <div className={styles.sectionHead}>
        <h2>Restore from a backup</h2>
        <p className={styles.sectionNote}>
          This replaces everything currently in the app — it isn't a merge. Your current data is
          saved to a timestamped file first, so a wrong file is recoverable.
        </p>
      </div>

      {error && <Alert>{error}</Alert>}

      <div className={styles.fileRow}>
        <input
          ref={fileInput}
          type="file"
          accept="application/json,.json"
          onChange={chooseFile}
          style={{ display: 'none' }}
        />
        <Button onClick={() => fileInput.current?.click()}>Choose backup file…</Button>
        {fileName && <span className={styles.fileName}>{fileName}</span>}
        <Button variant="danger" disabled={!payload} onClick={() => setConfirming(true)}>
          Restore
        </Button>
      </div>

      {summary && summary.length > 0 && (
        <div className={styles.summary}>
          This file contains:
          <ul className={styles.summaryList}>
            {summary.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      <ConfirmDialog
        open={confirming}
        title="Replace everything with this backup?"
        message="All current cars, services and schedules are removed and replaced. A snapshot of your current data is saved first, and you'll need to sign in again afterwards."
        confirmLabel="Replace all data"
        loading={restoring}
        error={error}
        onConfirm={() => void restore()}
        onCancel={() => setConfirming(false)}
      />
    </section>
  )
}

export function SettingsScreen() {
  return (
    <>
      <PageHeader title="Settings" />
      <div className={styles.page}>
        <ProfileSection />
        <PasswordSection />
        <UsersSection />
        <DatabaseSection />
        <ExportSection />
        <RestoreSection />
      </div>
    </>
  )
}
