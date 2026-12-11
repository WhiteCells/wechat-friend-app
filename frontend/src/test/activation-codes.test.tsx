import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { Theme } from '@astryxdesign/core/theme'
import { describe, expect, it, vi } from 'vitest'

import { themes, defaultThemeSlug } from '../astryx-themes'
import { ActivationCodesPage } from '../pages/ActivationCodesPage'

const codes = [
  {
    id: 1,
    code: 'LIC-AAAA-BBBB-CCCC',
    status: 'bound',
    note: '华东工作站',
    bound_at: '2026-01-01T00:00:00Z',
    created_at: '2026-01-01T00:00:00Z',
    bound_device: {
      id: 1,
      machine_id: 'PC-A-001',
      machine_name: '设计工作站 A',
      os_info: 'Windows 11 Pro',
      is_online: true,
      last_seen_at: '2026-01-01T00:00:00Z',
    },
    revoked_devices: [],
  },
  {
    id: 2,
    code: 'LIC-DDDD-EEEE-FFFF',
    status: 'available',
    note: null,
    bound_at: null,
    created_at: '2026-01-01T00:00:00Z',
    bound_device: null,
    revoked_devices: [
      {
        id: 9,
        machine_id: 'PC-OLD-009',
        machine_name: '旧工作站',
        reason: '设备更换',
        revoked_at: '2026-01-01T00:00:00Z',
      },
    ],
  },
]

describe('activation codes page', () => {
  it('renders codes, filters results and opens the creation dialog', async () => {
    window.localStorage.setItem('activation-console.token', 'test-admin-token')
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: true,
        status: 200,
        headers: {
          get: (name: string) =>
            name.toLowerCase() === 'content-type' ? 'application/json' : null,
        },
        json: async () => codes,
        text: async () => JSON.stringify(codes),
      })),
    )

    const user = userEvent.setup()
    render(
      <Theme theme={themes[defaultThemeSlug]}>
        <MemoryRouter>
          <ActivationCodesPage />
        </MemoryRouter>
      </Theme>,
    )

    expect(await screen.findByText('LIC-AAAA-BBBB-CCCC')).toBeInTheDocument()
    expect(screen.getByText('LIC-DDDD-EEEE-FFFF')).toBeInTheDocument()
    expect(screen.getByText('设计工作站 A')).toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: /待分配/ }))
    expect(screen.queryByText('LIC-AAAA-BBBB-CCCC')).not.toBeInTheDocument()
    expect(screen.getByText('LIC-DDDD-EEEE-FFFF')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /新增激活码/ }))
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('批量生成或创建自定义编码。')).toBeInTheDocument()
  })
})
