import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { Theme } from '@astryxdesign/core/theme'
import { describe, expect, it, vi } from 'vitest'

import { themes, defaultThemeSlug } from '../astryx-themes'
import { DevicesPage } from '../pages/DevicesPage'

const devices = [
  {
    id: 1,
    machine_id: 'PC-A-001',
    machine_name: '设计工作站 A',
    os_info: 'Windows 11 Pro',
    first_seen_at: '2026-01-01T00:00:00Z',
    last_seen_at: '2026-01-01T00:00:00Z',
    is_online: true,
    bound_code: {
      id: 10,
      code: 'LIC-AAAA-BBBB-CCCC',
      note: '华东工作站',
      bound_at: '2026-01-01T00:00:00Z',
    },
    revoked_codes: [
      {
        id: 30,
        code_id: 11,
        code: 'LIC-OLD1-OLD2-OLD3',
        reason: '设备更换',
        revoked_at: '2026-01-01T00:00:00Z',
      },
    ],
  },
  {
    id: 2,
    machine_id: 'PC-B-002',
    machine_name: '旧工作站 B',
    os_info: 'Windows 10',
    first_seen_at: '2026-01-01T00:00:00Z',
    last_seen_at: '2026-01-01T00:00:00Z',
    is_online: false,
    bound_code: null,
    revoked_codes: [
      {
        id: 31,
        code_id: 12,
        code: 'LIC-OLD4-OLD5-OLD6',
        reason: null,
        revoked_at: '2026-01-01T00:00:00Z',
      },
    ],
  },
]

describe('devices page', () => {
  it('shows unbind and allow-rebind actions on devices', async () => {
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
        json: async () => devices,
        text: async () => JSON.stringify(devices),
      })),
    )

    const user = userEvent.setup()
    render(
      <Theme theme={themes[defaultThemeSlug]}>
        <MemoryRouter>
          <DevicesPage />
        </MemoryRouter>
      </Theme>,
    )

    expect(await screen.findByText('设计工作站 A')).toBeInTheDocument()
    expect(screen.getByText('旧工作站 B')).toBeInTheDocument()
    expect(screen.getByText('未占线 · 原设备受限')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '解绑' })).toBeInTheDocument()

    const allowButtons = screen.getAllByRole('button', { name: '解除限制' })
    expect(allowButtons).toHaveLength(2)
    await user.click(allowButtons[1])
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('解除设备限制')).toBeInTheDocument()
    expect(within(dialog).getByText('LIC-OLD4-OLD5-OLD6')).toBeInTheDocument()
  })
})
