import { useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from 'react'
import { Session } from './session'

const AuthContext = createContext<Session | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient()
  const [session] = useState(() => new Session(queries))
  useEffect(() => {
    window.addEventListener('focus', session.checkExpiry)
    window.addEventListener('pageshow', session.checkExpiry)
    document.addEventListener('visibilitychange', session.checkExpiry)
    return () => {
      window.removeEventListener('focus', session.checkExpiry)
      window.removeEventListener('pageshow', session.checkExpiry)
      document.removeEventListener('visibilitychange', session.checkExpiry)
      session.logout()
    }
  }, [session])
  return <AuthContext.Provider value={session}>{children}</AuthContext.Provider>
}

export function useAuthentication() {
  const session = useContext(AuthContext)
  if (!session) throw new Error('AuthProvider is required')
  const state = useSyncExternalStore(session.subscribe, session.snapshot)
  return { session, state }
}
