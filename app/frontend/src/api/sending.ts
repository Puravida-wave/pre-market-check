import { ApiError, plainMessage } from '@shared/api/errors'
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useRef } from 'react'
import type { Api } from './api'
import { useChange } from './change'
import { keys } from './keys'

/** What a form needs of one change it sends: whether it is under way, what the server refused, and the one way to send it. */
export interface Sending<Args> {
  sending: boolean
  /** The server's own sentence for the last change it refused, or null. */
  refusal: string | null
  /**
   * Makes the change. Answers whether the server took it. One at a time: a call while one is under way does nothing and answers false, so Enter
   * pressed twice cannot send twice.
   */
  send: (args: Args) => Promise<boolean>
  /** Forgets the last refusal. It does nothing while a change is under way, so that a refusal still to come has a place to be said. */
  reset: () => void
}

/**
 * The one way a form sends a change of the desk. The server's refusal is kept as its own sentence for the form to say, and what was typed stays. A 409
 * means what is on screen is out of date, so everything is read again at once; `refused` hears every refusal first, to turn off what depends on it.
 */
export function useSending<Args>(record: (api: Api, args: Args) => Promise<unknown>, refused?: (refusal: ApiError) => void): Sending<Args> {
  const queryClient = useQueryClient()
  const working = useRef(false)
  const change = useChange(record)
  const { mutateAsync, reset: resetChange } = change
  const send = async (args: Args): Promise<boolean> => {
    if (working.current) return false
    working.current = true
    try {
      await mutateAsync(args)
      return true
    } catch (refusal) {
      if (refusal instanceof ApiError) {
        refused?.(refusal)
        if (refusal.status === 409) void queryClient.invalidateQueries({ queryKey: keys.desk })
      }
      return false
    } finally {
      working.current = false
    }
  }
  const reset = useCallback(() => {
    if (!working.current) resetChange()
  }, [resetChange])
  return { sending: change.isPending, refusal: change.error === null ? null : plainMessage(change.error), send, reset }
}
