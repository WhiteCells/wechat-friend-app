import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from '../App'

const admin = {
  id: 1,
  username: 'admin',
  created_at: '2026-01-01T00:00:00Z',
  last_login_at: '2026-01-01T00:00:00Z',
}

const dashboard = {
  stats: {
    total_codes: 12,
    available_codes: 5,
    bound_codes: 7,
    total_devices: 4,
    online_devices: 3,
    offline_devices: 1,
    occupancy_rate: 58.3,
  },
  recent_events: [],
  generated_at: '2026-01-01T00:00:00Z',
}

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null),
    },
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as Response
}

describe('admin login flow', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('logs in and opens the dashboard', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/admin/auth/login')) {
        return jsonResponse({
          access_token: 'test-admin-token',
          token_type: 'bearer',
          expires_in: 3600,
          admin,
        })
      }
      if (url.endsWith('/admin/dashboard')) {
        return jsonResponse(dashboard)
      }
      throw new Error(`Unexpected request: ${url}`)
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    render(<App />)

    expect(screen.getByRole('heading', { name: '管理员登录' })).toBeInTheDocument()
    await user.type(screen.getByLabelText(/管理员账号/), 'admin')
    await user.type(screen.getByLabelText(/密码/), 'TestPass123!')
    await user.click(screen.getByRole('button', { name: /进入控制台/ }))

    expect(await screen.findByText('授权占线分布')).toBeInTheDocument()
    expect(window.localStorage.getItem('activation-console.token')).toBe('test-admin-token')
    expect((await screen.findAllByText('58.3%')).length).toBeGreaterThan(0)
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/admin/auth/login'),
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('shows the server message when credentials are rejected', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jsonResponse({ detail: '用户名或密码错误' }, 401)),
    )

    const user = userEvent.setup()
    render(<App />)

    await user.type(screen.getByLabelText(/管理员账号/), 'admin')
    await user.type(screen.getByLabelText(/密码/), 'wrong-password')
    await user.click(screen.getByRole('button', { name: /进入控制台/ }))

    expect(await screen.findByText('用户名或密码错误')).toBeInTheDocument()
    expect(window.localStorage.getItem('activation-console.token')).toBeNull()
  })
})
