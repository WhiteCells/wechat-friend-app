import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { ThemeModeToggle } from '../components/ThemeModeToggle'
import { ThemeModeProvider } from '../theme/ThemeModeProvider'

describe('theme mode toggle', () => {
  it('switches between light and dark and persists the choice', async () => {
    const user = userEvent.setup()
    render(
      <ThemeModeProvider>
        <ThemeModeToggle />
      </ThemeModeProvider>,
    )

    const toggle = screen.getByRole('button', { name: '切换到深色模式' })
    await user.click(toggle)

    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(window.localStorage.getItem('keygate.theme-mode')).toBe('dark')
    expect(screen.getByRole('button', { name: '切换到浅色模式' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '切换到浅色模式' }))
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(window.localStorage.getItem('keygate.theme-mode')).toBe('light')
  })
})
