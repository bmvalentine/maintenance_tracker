import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '@/api/client'

interface AsyncState<T> {
  data: T | null
  error: string | null
  loading: boolean
  /** Re-runs the loader, e.g. after a mutation or a failed attempt. */
  reload: () => void
}

/**
 * Run an async loader on mount and whenever `deps` change.
 *
 * Results from a superseded run are discarded rather than cancelled, so a slow
 * first response cannot overwrite a fast second one.
 */
export function useAsync<T>(loader: () => Promise<T>, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [nonce, setNonce] = useState(0)

  const runId = useRef(0)
  const loaderRef = useRef(loader)
  loaderRef.current = loader

  useEffect(() => {
    const id = ++runId.current
    setLoading(true)
    setError(null)

    loaderRef
      .current()
      .then((result) => {
        if (id === runId.current) setData(result)
      })
      .catch((caught: unknown) => {
        if (id !== runId.current) return
        setError(caught instanceof ApiError ? caught.message : 'Something went wrong.')
      })
      .finally(() => {
        if (id === runId.current) setLoading(false)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])

  const reload = useCallback(() => setNonce((n) => n + 1), [])

  return { data, error, loading, reload }
}
