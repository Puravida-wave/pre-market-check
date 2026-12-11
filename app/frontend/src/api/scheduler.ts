import { queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import type { Schema } from './types'

/** GET /scheduler, and what starting or stopping it answers: whether a scheduler runs for this root, its jobs, the next ones and the last runs. */
export type Scheduler = Schema<'Scheduler'>

/**
 * GET /scheduler. It has no day: the scheduler belongs to the desk's root. The run strip names its next job on every screen, and Run shows the whole
 * of it, so the page asks the server once for both.
 */
export function schedulerQuery(api: Api) {
  return queryOptions({
    queryKey: deskKey('scheduler'),
    queryFn: ({ signal }) => api.get('/api/scheduler', { signal }),
  })
}

/** The scheduler of the desk. */
export function useScheduler() {
  return useQuery(schedulerQuery(useApi()))
}
