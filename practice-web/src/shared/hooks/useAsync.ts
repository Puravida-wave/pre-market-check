import { useCallback, useEffect, useRef, useState } from 'react'
import { plainMessage } from '../api/errors'

interface AsyncState<T> {
  status: 'loading' | 'ready' | 'error'
  data: T | null
  error: string | null
  /** The error was a "not found" from the server. */
  notFound: boolean
}

/** Run an async call when the inputs change. Answers that arrive late for old inputs are dropped. */
export function useAsync<T>(fn: () => Promise<T>, deps: readonly unknown[], enabled = true): AsyncState<T> & { reload: () => void; set: (v: T) => void } {
  const [state, setState] = useState<AsyncState<T>>({ status: enabled ? 'loading' : 'ready', data: null, error: null, notFound: false })
  const counter = useRef(0)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (!enabled) return
    const mine = ++counter.current
    setState((s) => ({ ...s, status: 'loading', error: null, notFound: false }))
    fn().then(
      (data) => {
        if (mine === counter.current) setState({ status: 'ready', data, error: null, notFound: false })
      },
      (error: unknown) => {
        if (mine === counter.current) {
          const notFound = typeof error === 'object' && error !== null && 'status' in error && (error as { status: number }).status === 404
          setState({ status: 'error', data: null, error: plainMessage(error), notFound })
        }
      },
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick, enabled])
  const reload = useCallback(() => setTick((t) => t + 1), [])
  const set = useCallback((data: T) => setState({ status: 'ready', data, error: null, notFound: false }), [])
  return { ...state, reload, set }
}
