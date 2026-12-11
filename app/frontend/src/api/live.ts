import { ApiError } from '@shared/api/errors'
import { queryOptions, useQuery, type QueryClient } from '@tanstack/react-query'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import { continued, fresh } from './liveHeld'
import { PROCESS_FOLLOW_MS, PROCESS_IDLE_MS } from './polling'
import type { Schema } from './types'

/** GET /live as the server answers it: the processes that run, the lines of the log since the cursor it was asked for, and the lines it let go. */
export type Live = Schema<'Live'>
/** A process that runs now, with the step it is at and whether the page may stop it. */
export type Running = Live['running'][number]
/** One line of the log of the day or of what a process prints, oldest first, each with an id that stays the same. */
export type LiveLine = Live['lines'][number]
export type LiveSource = LiveLine['source']

/** What the page keeps in its list: a line the server gave, or the one line that says how many lines it let go before the lines that follow it. */
export type Entry =
  | { kind: 'line'; id: string; line: LiveLine }
  | { kind: 'let-go'; id: string; count: number }

/** What the page holds of the live log: every answer added to the last, the cursor to ask from, and what the last answer said of what runs. */
export interface Held {
  day: Live['day']
  cursor: Live['cursor']
  running: Live['running']
  entries: Entry[]
  problems: Live['problems']
}

/** The code of the server's refusal for a cursor it does not hold: the page then asks again from the start of the day's latest lines. */
const BAD_CURSOR = 'bad_cursor'

const isBadCursor = (error: unknown): boolean => error instanceof ApiError && error.code === BAD_CURSOR

const liveKey = (day: string | undefined) => deskKey('live', day ?? null)

/**
 * The next state of the live log: with nothing held, the latest lines of the day (no `after`); with something held, what came after its cursor, added to
 * it. A cursor the server does not know (400 `bad_cursor`) starts the log again from no `after`, and what was held is let go.
 */
async function nextHeld(api: Api, client: QueryClient, day: string | undefined, signal: AbortSignal): Promise<Held> {
  const before = client.getQueryData<Held>(liveKey(day))
  if (before === undefined) return fresh(await api.get('/api/live', { query: { day }, signal }))
  try {
    return continued(before, await api.get('/api/live', { query: { day, after: before.cursor }, signal }))
  } catch (error) {
    if (!isBadCursor(error)) throw error
    return fresh(await api.get('/api/live', { query: { day }, signal }))
  }
}

/**
 * GET /live for a day: read once with no `after`, then again with the last cursor so that only what is new comes, every second while the answer says a
 * process runs and every 10 seconds when none does (the processes' own times). The next read starts when the last one ended. What it held is kept in the
 * query's data, so the Board's sidebar and the Logs screen, which both read it, hold one log and make one request. A day of its own has a key of its own.
 */
export function liveQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: liveKey(day),
    queryFn: ({ client, signal }) => nextHeld(api, client, day, signal),
    staleTime: 0,
    refetchInterval: (query) => (query.state.data !== undefined && query.state.data.running.length > 0 ? PROCESS_FOLLOW_MS : PROCESS_IDLE_MS),
  })
}

/** The live log of a day: what runs and the lines, oldest first, at most 2000 of them. */
export const useLive = (day: string | undefined) => useQuery(liveQuery(useApi(), day))
