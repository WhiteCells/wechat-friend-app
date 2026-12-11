import { Navigate, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'

import { useAuth } from '../auth/AuthContext'
import { AppLoading } from './AppLoading'

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { admin, isLoading } = useAuth()
  const location = useLocation()

  if (isLoading) return <AppLoading />
  if (!admin) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return children
}
