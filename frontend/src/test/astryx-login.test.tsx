import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Theme } from '@astryxdesign/core/theme'
import { describe, expect, it } from 'vitest'

import { themes, defaultThemeSlug } from '../astryx-themes'
import { AuthProvider } from '../auth/AuthContext'
import { LoginPage } from '../pages/LoginPage'
import { ThemeModeProvider } from '../theme/ThemeModeProvider'

describe('Astryx login page', () => {
  it('renders the Astryx login card with accessible fields', async () => {
    render(
      <ThemeModeProvider>
        <Theme theme={themes[defaultThemeSlug]} mode="light">
          <MemoryRouter initialEntries={['/login']}>
            <AuthProvider>
              <LoginPage />
            </AuthProvider>
          </MemoryRouter>
        </Theme>
      </ThemeModeProvider>,
    )

    expect(await screen.findByRole('heading', { name: '管理员登录' })).toBeInTheDocument()
    expect(screen.getByText('KeyGate')).toBeInTheDocument()
    expect(screen.getByLabelText(/管理员账号/)).toHaveValue('')
    expect(screen.getByLabelText(/密码/)).toHaveValue('')
    expect(screen.getByRole('button', { name: '进入控制台' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '切换到深色模式' })).toBeInTheDocument()
    expect(
      screen.queryByText('登录以管理激活码、设备占线和一机一码授权。'),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText('初始账号由后端 APP_ADMIN_USERNAME 与 APP_ADMIN_PASSWORD 配置。'),
    ).not.toBeInTheDocument()
    expect(screen.queryByText('KeyGate · Astryx Neutral Theme')).not.toBeInTheDocument()
  })
})

