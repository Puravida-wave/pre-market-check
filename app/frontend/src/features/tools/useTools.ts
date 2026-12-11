import { createContext, useContext } from 'react'
import type { ToolName, ToolSaid } from './toolWords'

/**
 * What the last tool said: in its own words when it worked, the server's sentence after "Refused:" when it did not, or, as a notice, the server's sentence for
 * a Stop that found no run to stop: nothing was refused, so it is said plainly.
 */
export interface ToolResult extends ToolSaid {
  tool: ToolName
  tone: 'ok' | 'error' | 'notice'
}

/**
 * What a person can start from the page, each sent under the name of the person who pressed: the server decides whether that name may. Only one tool
 * works at a time, and a press while one works does nothing. When one worked, everything the screens read is read again.
 */
export interface Tools {
  /** The tool that is working now. */
  busy: ToolName | null
  /** The tool that was started last, working or done, until what it said is dismissed. */
  last: ToolName | null
  result: ToolResult | null
  /**
   * The id of the process the last tool started, in GET /processes: the one the server lists for it while it works (the checks, the score and the others run
   * to their end inside their request), then the one its answer names. Null for a tool that starts none, and before the server lists it.
   */
  process: string | null
  /** Runs the checks for the open day; in sandbox mode `at` judges the day at a time of day, and null at its own clock. */
  runChecks: (by: string, at: string | null) => void
  runAgents: (by: string) => void
  stopAgents: (by: string) => void
  recheck: (by: string) => void
  startScheduler: (by: string) => void
  stopScheduler: (by: string) => void
  score: (by: string) => void
  checkPath: (by: string) => void
  loadSavedRun: () => void
  reset: (by: string) => void
  /** Take what the last tool said away. */
  dismiss: () => void
}

export const ToolsContext = createContext<Tools | null>(null)

/** The tools of the page, and what the last of them is doing or said. */
export function useTools(): Tools {
  const tools = useContext(ToolsContext)
  if (tools === null) throw new Error('useTools was called outside a ToolsProvider: the page hands its tools down from AppProviders.')
  return tools
}
