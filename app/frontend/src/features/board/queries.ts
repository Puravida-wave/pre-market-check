import { queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { useApi } from '../../api/context'
import { isRefusal } from '../../api/errors'
import { deskKey } from '../../api/keys'
import { useDay } from '../../lib/day'

/** The server's code for a day the checks have not run for: Today then has nothing to draw, and says so in the server's sentence. */
const NO_RUN = 'no_run'

/** What Today reads of a day: the answer, or the server's own sentence for why there is none yet (409 `no_run`). Every other refusal is a failed read. */
export type Reading<Answer> = { kind: 'answer'; answer: Answer } | { kind: 'no_run'; message: string }

async function orNoRun<Answer>(read: Promise<Answer>): Promise<Reading<Answer>> {
  try {
    return { kind: 'answer', answer: await read }
  } catch (refusal) {
    if (isRefusal(refusal) && refusal.code === NO_RUN) return { kind: 'no_run', message: refusal.message }
    throw refusal
  }
}

/** GET /overview: what Today draws of the markets, the checks behind them and the clock, worked out by the server, so the page draws and adds up nothing. */
export function overviewQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('overview', day ?? null),
    queryFn: ({ signal }) => orNoRun(api.get('/api/overview', { query: { day }, signal })),
  })
}

/** GET /board: each market with its blockers, whether a hold or trade can be recorded for it now, and its digest. */
export function boardQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('board', day ?? null),
    queryFn: ({ signal }) => orNoRun(api.get('/api/board', { query: { day }, signal })),
  })
}

/** The overview of the day that is open. */
export const useOverview = () => useQuery(overviewQuery(useApi(), useDay()))

/** The board of the day that is open. */
export const useBoard = () => useQuery(boardQuery(useApi(), useDay()))
