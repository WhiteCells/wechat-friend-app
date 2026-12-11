import { describe, expect, it } from 'vitest'

import { formatDateTime, formatRelative, percent } from '../utils/format'

describe('format utilities', () => {
  it('formats percentages without redundant decimals', () => {
    expect(percent(50)).toBe('50%')
    expect(percent(58.25)).toBe('58.3%')
  })

  it('handles missing timestamps', () => {
    expect(formatDateTime(null)).toBe('—')
    expect(formatRelative(undefined)).toBe('—')
  })

  it('formats a valid Chinese date', () => {
    const formatted = formatDateTime('2026-01-02T03:04:00Z')
    expect(formatted).not.toBe('—')
    expect(formatted).toContain('2026')
  })
})
