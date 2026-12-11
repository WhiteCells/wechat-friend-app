import { flushSync } from 'react-dom'
import { Moon, Sun } from 'lucide-react'
import { Icon } from '@astryxdesign/core/Icon'
import { IconButton } from '@astryxdesign/core/IconButton'

import { useThemeMode } from '../theme/ThemeModeProvider'

export function ThemeModeToggle() {
  const { mode, toggleMode } = useThemeMode()
  const isDark = mode === 'dark'
  const label = isDark ? '切换到浅色模式' : '切换到深色模式'

  const handleClick = () => {
    const reduceMotion =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches

    if (typeof document.startViewTransition === 'function' && !reduceMotion) {
      document.startViewTransition(() => {
        // The theme attribute and color-scheme are written in a layout effect;
        // flushing makes them part of the incoming snapshot.
        flushSync(toggleMode)
      })
      return
    }

    toggleMode()
  }

  return (
    <IconButton
      label={label}
      tooltip={label}
      icon={<Icon icon={isDark ? Sun : Moon} size="sm" />}
      variant="ghost"
      size="sm"
      onClick={handleClick}
    />
  )
}
