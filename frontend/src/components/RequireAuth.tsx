import { Navigate, useLocation } from 'react-router'
import type { ReactNode } from 'react'
import { useAuth } from '@/auth/useAuth'
import { LoadingState } from './ui/Feedback'

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  // Waiting for the initial session check, otherwise a valid session would
  // briefly bounce to the login screen on every page load.
  if (loading) return <LoadingState label="Checking your session…" />

  if (!user) {
    // Remember where they were headed so login can send them back there.
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  return <>{children}</>
}
