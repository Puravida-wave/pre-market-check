import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import type { Schema } from './types'

/** GET /controls as a whole: the limits, the roles and people, the agent stage, the limits of a run, the job card, the harness and what the runs cost. */
export type Controls = Schema<'Controls'>

/**
 * GET /controls: how the desk controls the system. Settings shows all of it, and the run strip names the model a run of the agents is pinned to, so the
 * page asks the server once for both. A part that could not be read is null, with its sentence in `problems`.
 */
export function controlsQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('controls', day ?? null),
    queryFn: ({ signal }) => api.get('/api/controls', { query: { day }, signal }),
  })
}

/** The controls of the day that is open. */
export function useControls() {
  return useQuery(controlsQuery(useApi(), useDay()))
}
