import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Theme } from '@astryxdesign/core/theme'

import { AuthProvider } from './auth/AuthContext'
import { themes, defaultThemeSlug } from './astryx-themes'
import { AppLayout } from './components/AppLayout'
import { PageLoader } from './components/Loader'
import { ProtectedRoute } from './components/ProtectedRoute'
import { ThemeModeProvider, useThemeMode } from './theme/ThemeModeProvider'
import { LoginPage } from './pages/LoginPage'

const loadDashboardPage = () => import('./pages/DashboardPage')
const loadActivationCodesPage = () => import('./pages/ActivationCodesPage')
const loadDevicesPage = () => import('./pages/DevicesPage')
const loadNotFoundPage = () => import('./pages/NotFoundPage')

const DashboardPage = lazy(() =>
  loadDashboardPage().then((module) => ({ default: module.DashboardPage })),
)
const ActivationCodesPage = lazy(() =>
  loadActivationCodesPage().then((module) => ({
    default: module.ActivationCodesPage,
  })),
)
const DevicesPage = lazy(() =>
  loadDevicesPage().then((module) => ({ default: module.DevicesPage })),
)
const NotFoundPage = lazy(() =>
  loadNotFoundPage().then((module) => ({ default: module.NotFoundPage })),
)

function ThemedApp() {
  const { mode } = useThemeMode()

  useEffect(() => {
    // Warm route chunks in the background so navigation is not held up by a slow network.
    const timer = window.setTimeout(() => {
      void Promise.allSettled([
        loadDashboardPage(),
        loadActivationCodesPage(),
        loadDevicesPage(),
        loadNotFoundPage(),
      ])
    }, 400)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={mode}>
      <BrowserRouter>
        <AuthProvider>
          <Suspense fallback={<PageLoader label="正在加载控制台" />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<DashboardPage />} />
                <Route path="/codes" element={<ActivationCodesPage />} />
                <Route path="/devices" element={<DevicesPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Route>
            </Routes>
          </Suspense>
        </AuthProvider>
      </BrowserRouter>
    </Theme>
  )
}

export default function App() {
  return (
    <ThemeModeProvider>
      <ThemedApp />
    </ThemeModeProvider>
  )
}
