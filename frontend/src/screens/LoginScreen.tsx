import { useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { ApiError } from '@/api/client'
import { useAuth } from '@/auth/useAuth'
import { DatabaseBadge } from '@/components/DatabaseBadge'
import { Button } from '@/components/ui/Button'
import { PasswordField, TextField } from '@/components/ui/Field'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import styles from './LoginScreen.module.css'

export function LoginScreen() {
  const { user, loading, signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const destination = (location.state as { from?: string } | null)?.from ?? '/'

  if (loading) return <LoadingState label="Checking your session…" />
  if (user) return <Navigate to={destination} replace />

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await signIn(username.trim(), password)
      navigate(destination, { replace: true })
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : 'Something went wrong. Please try again.',
      )
      setPassword('')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <div className={styles.brand}>
          <span className={styles.brandMark} aria-hidden="true">
            MT
          </span>
          <div>
            <h1>Maintenance Tracker</h1>
            <p className={styles.subtitle}>Sign in to continue</p>
          </div>
        </div>

        <form className={styles.form} onSubmit={handleSubmit}>
          {/* Before the error, since "wrong password" on a scratch database
              usually means the accounts are simply different ones. */}
          <DatabaseBadge standalone />
          {error && <Alert>{error}</Alert>}

          <TextField
            label="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoFocus
            required
          />

          <PasswordField
            label="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />

          <Button type="submit" variant="primary" size="large" fullWidth loading={submitting}>
            Sign in
          </Button>
        </form>
      </div>
    </div>
  )
}
