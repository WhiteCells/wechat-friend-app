import { useCallback, useEffect, useRef, useState } from 'react'

import { apiRequest } from '../api/client'

const responseCache = new Map<string, unknown>()

export function clearPollingCache(): void {
  responseCache.clear()
}

export async function preloadPollingData(paths: readonly string[]): Promise<void> {
  await Promise.allSettled(
    paths.map(async (path) => {
      if (responseCache.has(path)) return
      const data = await apiRequest<unknown>(path)
      responseCache.set(path, data)
    }),
  )
}

export function usePolling<T>(path: string, intervalMs = 15_000) {
  const cached = responseCache.get(path) as T | undefined
  const [data, setData] = useState<T | null>(cached ?? null)
  const [isLoading, setIsLoading] = useState(cached === undefined)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const requestVersion = useRef(0)

  const load = useCallback(
    async (silent = false) => {
      const version = ++requestVersion.current
      if (silent) {
        setIsRefreshing(true)
      } else {
        setIsLoading(true)
      }

      try {
        const response = await apiRequest<T>(path)
        responseCache.set(path, response)
        if (version === requestVersion.current) {
          setData(response)
          setError(null)
        }
      } catch (caught) {
        if (version === requestVersion.current) {
          setError(caught instanceof Error ? caught.message : '加载失败')
        }
      } finally {
        if (version === requestVersion.current) {
          setIsLoading(false)
          setIsRefreshing(false)
        }
      }
    },
    [path],
  )

  useEffect(() => {
    // Fetching is external synchronization. State is updated only after the async request resolves.
    // oxlint-disable-next-line react/set-state-in-effect
    void load()
    const timer = window.setInterval(() => void load(true), intervalMs)
    return () => {
      requestVersion.current += 1
      window.clearInterval(timer)
    }
  }, [intervalMs, load])

  return {
    data,
    isLoading,
    isRefreshing,
    error,
    refresh: () => load(true),
    setData,
  }
}
