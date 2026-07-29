import { createContext } from 'react'
import type { User } from '@/api/types'

export interface AuthContextValue {
  user: User | null
  /** True until the initial session check finishes, so routes don't flash. */
  loading: boolean
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => Promise<void>
  setUser: (user: User) => void
}

// Kept apart from the provider component: a module that exports both a
// component and a non-component breaks React Fast Refresh.
export const AuthContext = createContext<AuthContextValue | null>(null)
