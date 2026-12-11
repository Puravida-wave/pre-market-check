import { useChange } from '../../api/change'
import type { Limit } from './types'

/** One change of a limit: which limit, the value as it was typed, the saved name it is set under, and a reason (empty when none was given). */
export interface SetLimit {
  limit: Limit
  value: string
  by: string
  why: string
}

/**
 * PUT /settings, the one call that sets a limit. The value is sent as it was typed: the server reads the number from it and has the last word. It is held
 * by the part, not by the form, so that what the server answers is not lost when the form is closed before it does.
 */
export function useLimitChange() {
  return useChange((api, { limit, value, by, why }: SetLimit) => {
    const reason = why === '' ? {} : { why }
    return api.put('/api/settings', { body: { key: limit.key, value, by, ...reason } })
  })
}

export type LimitChange = ReturnType<typeof useLimitChange>
