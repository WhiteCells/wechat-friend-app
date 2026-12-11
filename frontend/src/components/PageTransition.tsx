import { useEffect, useRef, type ReactNode } from 'react'
import { VStack } from '@astryxdesign/core/Layout'
import { useLocation } from 'react-router-dom'

export function PageTransition({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const location = useLocation()

  useEffect(() => {
    const node = ref.current
    if (!node || typeof node.animate !== 'function') return
    if (
      typeof window.matchMedia !== 'function' ||
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      return
    }

    const styles = getComputedStyle(document.documentElement)
    const duration = Number.parseFloat(styles.getPropertyValue('--duration-fast')) || 175
    const easing =
      styles.getPropertyValue('--ease-entrance').trim() || 'cubic-bezier(0.24, 1, 0.4, 1)'

    const animation = node.animate(
      [
        { opacity: 0.6, transform: 'translateY(6px)' },
        { opacity: 1, transform: 'translateY(0)' },
      ],
      { duration, easing, fill: 'both' },
    )
    animation.onfinish = () => animation.cancel()
    return () => animation.cancel()
  }, [location.pathname])

  return (
    <VStack ref={ref} gap={5} width="100%">
      {children}
    </VStack>
  )
}
