import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import type { Schema } from './types'

/** GET /logs as a whole: the guard's log, the runs of the agents, the schedule, the desk log, and the one timeline the Logs screen shows. */
export type Logs = Schema<'Logs'>
export type LogRow = Logs['timeline'][number]
export type RowDetail = NonNullable<LogRow['detail']>
export type RowKind = LogRow['kind']
export type RowGroup = NonNullable<LogRow['group']>
/** One run of the agents. `Logs['agent_runs']` is null when the server could not read the runs: the page says so, and never takes it for none. */
export type AgentRunRecord = NonNullable<Logs['agent_runs']>[number]

/** The order the server gives the timeline in: the day's own, oldest first, or newest first. The server turns it over; the page sorts nothing. */
export type LogOrder = 'oldest' | 'newest'

/**
 * GET /logs: what happened on the day, in the order it happened (oldest first unless `order` says `newest`), built by the server. Logs shows its
 * `timeline`, newest first, and so does the sidebar of the desk: both ask for the same read. Run asks for it too, newest first, for the calls of the agents
 * it shows; the runs of the agents (`agent_runs`) keep the day's own order, oldest first, whatever order the timeline is asked in.
 */
export function logsQuery(api: Api, day: string | undefined, order?: LogOrder) {
  return queryOptions({
    queryKey: deskKey('logs', day ?? null, order ?? null),
    queryFn: ({ signal }) => api.get('/api/logs', { query: { day, order }, signal }),
  })
}

/** The logs of the day that is open, in the day's own order or in the order asked for. */
export const useLogs = (order?: LogOrder) => useQuery(logsQuery(useApi(), useDay(), order))
