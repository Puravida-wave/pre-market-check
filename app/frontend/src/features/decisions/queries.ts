import { queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { useApi } from '../../api/context'
import { deskKey } from '../../api/keys'
import { useDay } from '../../lib/day'

/**
 * GET /feedback: every decision on a draft, every answer to an explanation, every hold or trade and every note of the day, newest first, the memory a
 * person approved, and what the decisions became. A record file that cannot be read is null in its place, with its sentence in `problems`.
 */
export function feedbackQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('feedback', day ?? null),
    queryFn: ({ signal }) => api.get('/api/feedback', { query: { day }, signal }),
  })
}

/** The feedback of the day that is open. */
export function useFeedback() {
  return useQuery(feedbackQuery(useApi(), useDay()))
}
