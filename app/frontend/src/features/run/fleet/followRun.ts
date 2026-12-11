import type { AgentRunRecord, LogRow } from '../../../api/logs'
import { NOT_RECORDED } from '../../../components/NotRecorded'
import { outcomeWords } from '../../../components/runOutcome'

/** The rows of the run on show, and the record of how it ended, or null while it is on or when nothing was recorded. */
export interface RunOnShow {
  rows: LogRow[]
  ended: AgentRunRecord | null
}

const byTheAgents = (row: LogRow): boolean => row.source === 'calls' || row.source === 'agents'

/** The moment a text names, or null when it is not one. */
const momentOf = (text: string): number | null => {
  const at = Date.parse(text)
  return Number.isNaN(at) ? null : at
}

/** When a run ended, or, for a record that has no end, when it began. */
const endOf = (run: AgentRunRecord): string | null => run.finished_at ?? run.started_at

/**
 * Whether a moment falls after `after` and up to `through`. A bound that is null, or is not a moment, is no bound; a row with no time, or a time that
 * is not a moment, cannot be put outside the run, so it is inside: a row is never dropped for a time nobody recorded.
 */
function between(at: string | null, after: string | null, through: string | null): boolean {
  const when = at === null ? null : momentOf(at)
  if (when === null) return true
  const from = after === null ? null : momentOf(after)
  const to = through === null ? null : momentOf(through)
  return (from === null || when > from) && (to === null || when <= to)
}

/**
 * The calls and the runs of the agents, from the day's timeline, that belong to one run: the one that is on, or the last one that was. The server
 * writes a run's record when it ends, so a run that is on has none yet: its rows are those after the last record ended (or after the start of a record
 * that has no end, which is the run itself). A run that has ended keeps its rows, from the end of the run before it to its own end. The rows stay in
 * the order the server gave them.
 */
export function runOnShow(timeline: readonly LogRow[], runs: readonly AgentRunRecord[], working: boolean): RunOnShow {
  const last = runs.at(-1) ?? null
  const unfinished = last !== null && last.finished_at === null
  const current = working ? (unfinished ? last : null) : last
  const before = current === null ? last : (runs.at(-2) ?? null)
  const after = before === null ? null : endOf(before)
  const through = current === null ? null : current.finished_at
  return { rows: timeline.filter((row) => byTheAgents(row) && between(row.at, after, through)), ended: working ? null : last }
}

/** How the last run ended, in the record's words: its outcome, then its note when it has one. With no record, that it is not recorded. */
export const endedWords = (run: AgentRunRecord | null): string => {
  if (run === null) return `How it ended: ${NOT_RECORDED}.`
  return `How it ended: ${outcomeWords(run)}.${run.note === null || run.note === '' ? '' : ` ${run.note}`}`
}

/**
 * The one line over the rows of the run on show. While the agents work it says only that no call has been made yet, when none has. Once nothing works
 * it says how the last run ended, or that the agents have not run when there is no record and no row.
 */
export function standingWords(rows: readonly LogRow[], ended: AgentRunRecord | null, working: boolean): string | null {
  if (working) return rows.length === 0 ? 'The agents have made no call in this run yet.' : null
  return rows.length === 0 && ended === null ? 'The agents have not run for this day.' : endedWords(ended)
}
