import { queryOptions, skipToken, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import { PROCESS_FOLLOW_MS, PROCESS_IDLE_MS, whileOn } from './polling'
import type { Schema } from './types'

/** A process the App started, as GET /processes lists it: what it is, who started it, when, the seconds the server counted, where it stands and its steps. */
export type Process = Schema<'Process'>
/** One process as GET /processes/{id} gives it: the same, and everything it printed (the end of it, when it printed more than the server keeps). */
export type ProcessDetail = Schema<'ProcessDetail'>
export type Processes = Schema<'Processes'>
export type ProcessState = Process['state']
export type ProcessKind = Process['kind']

/** Whether a process is still going: the server's `state`, and no other sign. */
export const isRunning = (process: Pick<Process, 'state'>): boolean => process.state === 'running'

/** How many of a list run now. */
export const runningIn = (list: Processes): number => list.processes.filter(isRunning).length

/**
 * Whether a process of the open day runs: one the server gives a day. The scheduler and the Terminal have none, and they run for as long as a person
 * leaves them on, so they say nothing of a run that moves the steps.
 */
export const dayRuns = (list: Processes): boolean => list.processes.some((process) => isRunning(process) && process.day !== null)

/** The newest process of a kind that runs now, or null: the list is the server's, newest first. */
export const runningOf = (list: Processes, kind: ProcessKind): Process | null => (
  list.processes.find((process) => process.kind === kind && isRunning(process)) ?? null
)

/**
 * GET /processes: the processes the App started, newest first, the day's and those of no day. It is read every second while any runs and every 10 seconds
 * otherwise, so that one started by another person, or by a schedule, shows within seconds. The next read starts when the last one ended.
 */
export function processesQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: deskKey('processes', day ?? null),
    queryFn: ({ signal }) => api.get('/api/processes', { query: { day }, signal }),
    refetchInterval: (query) => (query.state.data !== undefined && runningIn(query.state.data) > 0 ? PROCESS_FOLLOW_MS : PROCESS_IDLE_MS),
  })
}

/**
 * GET /processes/{id}: one process and its whole output, read every second while it runs, and once more when it has ended. With no id there is nothing to
 * read, and nothing is asked.
 */
export function processQuery(api: Api, id: string | null) {
  return queryOptions({
    queryKey: deskKey('process', id),
    queryFn: id === null ? skipToken : ({ signal }) => api.get('/api/processes/{id}', { params: { id }, signal }),
    refetchInterval: whileOn<ProcessDetail>(isRunning, PROCESS_FOLLOW_MS),
  })
}

/** The processes of the day that is open. */
export const useProcesses = () => useQuery(processesQuery(useApi(), useDay()))

/** One process by its id, or nothing while there is none to follow. */
export const useProcess = (id: string | null) => useQuery(processQuery(useApi(), id))
