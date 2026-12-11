import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import type { Schema } from './types'

/** GET /morning as a whole: the run, the agents, the number check, the items, what a decision needs, and what waits for a person. */
export type Morning = Schema<'Morning'>
export type MorningItem = Morning['morning']['items'][number]
export type Decide = NonNullable<Morning['decide']>
export type DecideDraft = Decide['drafts'][number]
export type DecideExplanation = Decide['explanations'][number]

/**
 * GET /morning: what the results opened from a market, To decide and the count beside its tab are made from, so the page asks the server once
 * for all of them. A day with no run is an answer (`morning.has_run` false), not a refusal.
 */
export function morningQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('morning', day ?? null),
    queryFn: ({ signal }) => api.get('/api/morning', { query: { day }, signal }),
  })
}

/** The morning of the day that is open. */
export function useMorning() {
  return useQuery(morningQuery(useApi(), useDay()))
}
