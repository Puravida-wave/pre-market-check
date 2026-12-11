import type { ApiError } from '@shared/api/errors'
import { formatUtc, joinNatural } from '@shared/lib/format'
import { isRefusal } from '../../api/errors'
import type { Process } from '../../api/processes'
import { keyedTexts } from '../../lib/rowKeys'
import type { AgentsStarted, ChecksRun, PathRun, RecheckStarted, ResetAnswer, SavedRun, ScoreRun } from './types'

/** What a person can start from the page. One works at a time. */
export type ToolName = 'checks' | 'agents' | 'stop' | 'recheck' | 'scheduler' | 'score' | 'path' | 'saved' | 'reset'

/** Why a tool's button is off while another tool works: one runs at a time. */
export const ONE_AT_A_TIME = 'A tool is working: one runs at a time.'

/** What a tool's button says while the tool works: what it is doing, in words, beside the spinner. */
export const BUSY: Record<ToolName, string> = {
  checks: 'Running the checks…',
  agents: 'Starting the agents…',
  stop: 'Stopping the agents…',
  recheck: 'Starting the recheck…',
  scheduler: 'Asking the scheduler…',
  score: 'Scoring the run…',
  path: 'Checking the path…',
  saved: 'Loading the saved run…',
  reset: 'Making the sandbox again…',
}

/** What a tool is called over its block of progress, when the server has not named its process yet. */
export const TITLE: Record<ToolName, string> = {
  checks: 'Run the checks',
  agents: 'Run of the agents',
  stop: 'Stop the agents',
  recheck: 'Recheck',
  scheduler: 'Scheduler',
  score: 'Score the run',
  path: 'Check the path',
  saved: 'Load the saved run',
  reset: 'Make the sandbox again',
}

/** The kind of process each tool starts, as GET /processes names it. Stopping the agents starts none. */
export const KIND_OF: Record<ToolName, Process['kind'] | null> = {
  checks: 'checks',
  agents: 'agents',
  stop: null,
  recheck: 'recheck',
  scheduler: 'scheduler',
  score: 'score',
  path: 'path',
  saved: 'saved_run',
  reset: 'reset',
}

/** The button's words: what it is doing while its tool works, and what it does otherwise. */
export const doing = (busy: ToolName | null, tool: ToolName, idle: string): string => (busy === tool ? BUSY[tool] : idle)

/** What a tool says while it works. */
export const WORKING: Record<ToolName, string> = {
  checks: 'Running the checks.',
  agents: 'Starting the agents.',
  stop: 'Stopping the agents.',
  recheck: 'Starting the recheck.',
  scheduler: 'Asking the scheduler.',
  score: 'Scoring the run.',
  path: "Checking the path over the run's log.",
  saved: 'Loading the saved run into the copy.',
  reset: 'Making the sandbox again from the repo.',
}

/** What a tool said when it was done: its own words and the lines the server gave, each with the key it is drawn by. */
export interface ToolSaid {
  text: string
  lines: { key: string; text: string }[]
  /** The id of the process the tool started, as GET /processes lists it. A tool that starts none has no id. */
  process?: string
  /** The id of the run the tool made, as the server gave it, for the tool that makes one (the checks). It is also in `text`; the block says it apart. */
  run?: string
}

const plainly = (text: string, process?: string): ToolSaid => ({ text, lines: [], process })

/** What one run may use, as the job card holds it. The cost is the text the server wrote for it, and a card with no number for it names none. */
const allowed = (limits: AgentsStarted['limits']): string[] => {
  const used = [`${limits.max_turns} turns`, `${limits.max_minutes} minutes`]
  return limits.max_budget_usd === null ? used : [...used, limits.max_budget_usd]
}

const verdict = (label: string, passed: boolean): string => ` ${label}: ${passed ? 'passed' : 'did not pass'}.`

export const saidChecks = (answer: ChecksRun): ToolSaid => ({
  text: `The checks ran. Run ${answer.run_id}.`,
  lines: answer.lines.map((line) => ({ key: line.key, text: `Step ${line.n}: ${line.summary}` })),
  process: answer.process,
  run: answer.run_id,
})

/** The run goes on in the background: the page says when it started and what it may use, as the server gave them. */
export const saidAgents = ({ started_at, limits, process }: AgentsStarted): ToolSaid => plainly(
  `The agents started at ${formatUtc(started_at)} on ${limits.model}. They may use ${joinNatural(allowed(limits))}.`,
  process,
)

/** A stop that found no run to stop says the server's sentence as it is: a notice, with nothing refused and nothing made. */
export const saidNothingToStop = (sentence: string): ToolSaid => plainly(sentence)
export const saidStopped = (): ToolSaid => plainly('The run of the agents was asked to stop. The steps say where it stopped.')

export const saidRecheck = ({ started_at, process }: RecheckStarted): ToolSaid => plainly(`The recheck started at ${formatUtc(started_at)}.`, process)

/** The scheduler is on or off; a start gives the id of the process it began, a stop none. */
export const saidScheduler = (running: boolean, process?: string): ToolSaid => plainly(running ? 'The scheduler is on.' : 'The scheduler is off.', process)

export const saidSavedRun = (answer: SavedRun): ToolSaid => ({
  text: `The saved run is loaded into the sandbox copy.${verdict('Number check', answer.cite_passed)}${verdict('Path check', answer.path_passed)}`,
  lines: keyedTexts(answer.loaded),
  process: answer.process,
})

export const saidScore = (answer: ScoreRun): ToolSaid => ({
  text: answer.report,
  lines: keyedTexts(answer.lines.map((line) => `${line.label} ${line.got} of ${line.of}`)),
  process: answer.process,
})

export const saidPath = (answer: PathRun): ToolSaid => (
  plainly(`${answer.passed ? 'The path check passed.' : 'The path check did not pass.'} ${answer.report}`.trim(), answer.process)
)

export const saidReset = ({ made_at, process }: ResetAnswer): ToolSaid => plainly(
  `The sandbox was made again from the repo at ${formatUtc(made_at)}. What was decided in the old copy goes with it.`,
  process,
)

/** A refusal always starts with this word, so it differs from an answer by its words and not by its colour. */
export const refused = (sentence: string): ToolSaid => plainly(`Refused: ${sentence}`)

/** The code of the server's sentence for a stop that finds nothing to stop: the run ended, or none was started here. It is a notice, not a refusal. */
export const NOTHING_TO_STOP = 'nothing_running'

/**
 * What a change that failed says. A refusal is the server's sentence after "Refused:"; a failure that is not a refusal (the server is gone, an answer the
 * page cannot read) is said as the client said it, which is never the server's word.
 */
export function failed(error: ApiError): ToolSaid {
  const { message } = error
  return isRefusal(error) ? refused(message) : plainly(message)
}
