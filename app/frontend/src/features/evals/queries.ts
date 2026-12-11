import { queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { useApi } from '../../api/context'
import { deskKey } from '../../api/keys'
import type { Schema } from '../../api/types'
import { useDay } from '../../lib/day'

export type Evals = Schema<'Evals'>

/**
 * GET /evals: the three levels of the evals for a day, each as what a person's `score`, `path` or `judge` wrote it, the number check, and one case for
 * every day under inputs/. The key hangs under `desk`, so a new version of the server makes the screen read again.
 */
export function evalsQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('evals', day ?? null),
    queryFn: ({ signal }) => api.get('/api/evals', { query: { day }, signal }),
  })
}

/** The evals of the day that is open. */
export function useEvals() {
  return useQuery(evalsQuery(useApi(), useDay()))
}
