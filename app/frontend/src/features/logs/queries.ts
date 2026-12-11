import { keepPreviousData, queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { useApi } from '../../api/context'
import { deskKey } from '../../api/keys'
import { useDay } from '../../lib/day'

/**
 * GET /history: the record kept for good, a page of 25 of its newest rows at a time. The server turns the pages. The page that was on screen stays
 * until the next one is read, so a press of Next 25 never empties the part.
 */
export function historyQuery(api: Api, day: string | undefined, page: number) {
  return queryOptions({
    queryKey: deskKey('history', day ?? null, page),
    queryFn: ({ signal }) => api.get('/api/history', { query: { day, page: String(page) }, signal }),
    placeholderData: keepPreviousData,
  })
}

/** One page of the history of the day that is open. */
export const useHistory = (page: number) => useQuery(historyQuery(useApi(), useDay(), page))
