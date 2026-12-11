/* oxlint-disable react/only-export-components -- The context hook is intentionally colocated. */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import {
  api,
  clearStoredToken,
  getStoredToken,
  storeToken,
  UNAUTHORIZED_EVENT,
} from '../api/client'
import type { Admin } from '../api/types'
import { clearPollingCache } from '../hooks/usePolling'

interface AuthContextValue {
  admin: Admin | null
  isLoading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [admin, setAdmin] = useState<Admin | null>(null)
  const [isLoading, setIsLoading] = useState(() => Boolean(getStoredToken()))

  const logout = useCallback(() => {
    clearStoredToken()
    clearPollingCache()
    setAdmin(null)
  }, [])

  useEffect(() => {
    if (!getStoredToken()) return

    let cancelled = false
    api
      .me()
      .then((profile) => {
        if (!cancelled) setAdmin(profile)
      })
      .catch(() => {
        if (!cancelled) logout()
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [logout])

  useEffect(() => {
    const handleUnauthorized = () => logout()
    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
  }, [logout])

  const login = useCallback(async (username: string, password: string) => {
    const response = await api.login(username, password)
    storeToken(response.access_token)
    setAdmin(response.admin)
  }, [])

  const value = useMemo(
    () => ({ admin, isLoading, login, logout }),
    [admin, isLoading, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
