import type { ApiError } from '@shared/api/errors'
import { useQuery, type MutationStatus } from '@tanstack/react-query'
import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { useChange } from '../../api/change'
import { useApi } from '../../api/context'
import { PROCESS_FOLLOW_MS } from '../../api/polling'
import { isRunning, processesQuery, type Process } from '../../api/processes'
import { useDay } from '../../lib/day'
import { startsOf, type Begin, type Start } from './toolCalls'
import { failed, KIND_OF, NOTHING_TO_STOP, saidNothingToStop, type ToolName, type ToolSaid } from './toolWords'
import { ToolsContext, type ToolResult, type Tools } from './useTools'

/**
 * Holds the tools of the page above the screens and the days, so that a tool that is working keeps working, and keeps its words, when another screen or
 * another day is opened. One mutation carries them all, so that one works at a time, and the foundation's `useChange` marks every read out of date
 * when one worked.
 *
 * The checks and the tools like them answer when they are done, so while one works the page finds its process in GET /processes: the newest running one of
 * its kind that was not listed when the tool began (the list is read every second meanwhile). Once the answer is there, it names the process.
 */
export function ToolsProvider({ children }: { children: ReactNode }) {
  const day = useDay()
  const { mutate, reset, status, variables, data, error } = useChange((api, start: Start) => start.call(api))
  const isPending = status === 'pending'
  const listed = useQuery({ ...processesQuery(useApi(), day), enabled: isPending, refetchInterval: PROCESS_FOLLOW_MS })
  const [before, setBefore] = useState<readonly string[] | null>(null)
  const known = listed.data === undefined ? null : listed.data.processes.map((one) => one.id)
  const begin = useCallback<Begin>((tool, call) => {
    if (isPending) return
    setBefore(known)
    mutate({ tool, call })
  }, [isPending, known, mutate])
  const busy = isPending && variables !== undefined ? variables.tool : null
  const last = variables === undefined ? null : variables.tool
  const result = useMemo(() => resultOf(variables?.tool, status, data, error), [variables, status, data, error])
  const process = status === 'success' && data !== undefined ? (data.process ?? null) : discovered(busy, listed.data?.processes, before)

  const starts = useMemo(() => startsOf(day, begin), [begin, day])
  const tools = useMemo<Tools>(() => ({ ...starts, busy, last, result, process, dismiss: reset }), [starts, busy, last, result, process, reset])

  return <ToolsContext value={tools}>{children}</ToolsContext>
}

/** The process a working tool has started: the newest the server lists that runs, is of the tool's kind, and was not listed before the tool began. */
function discovered(tool: ToolName | null, listed: readonly Process[] | undefined, before: readonly string[] | null): string | null {
  const kind = tool === null ? null : KIND_OF[tool]
  if (kind === null || listed === undefined) return null
  return listed.find((one) => one.kind === kind && isRunning(one) && before?.includes(one.id) !== true)?.id ?? null
}

/**
 * What the last tool said: its answer in its own words, or the server's sentence for a refusal. A failure that is not a refusal is said as the client
 * said it.
 */
function resultOf(tool: ToolName | undefined, status: MutationStatus, data: ToolSaid | undefined, error: ApiError | null): ToolResult | null {
  if (tool === undefined) return null
  if (status === 'success' && data !== undefined) return { tool, tone: 'ok', ...data }
  if (status === 'error' && error !== null) {
    return error.code === NOTHING_TO_STOP ? { tool, tone: 'notice', ...saidNothingToStop(error.message) } : { tool, tone: 'error', ...failed(error) }
  }
  return null
}
