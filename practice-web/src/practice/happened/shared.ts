import type { AgentRecord, CheckItem, Evidence, Ready, ReadyCheck, RunState, StateId } from '../../shared/api/types'
import { capital, timeUtc } from '../../shared/lib/format'
import { ruleEntry } from '../../shared/lib/trace'
import { scrubPaths } from '../../shared/lib/paths'
import { STATE_LABEL } from '../../shared/lib/states'
import { cellOf, numberIn, rowOf, rowsOf, subjectOf } from './evidence'
import type { Chip, Cite, ItemCard, Tone } from './types'

const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']

/** "three" for 3, up to ten. Beyond that the digits. */
export const numberWord = (n: number): string => WORDS[n] ?? String(n)

export const capitalNumber = (n: number): string => capital(numberWord(n))

const STATE_TONE: Record<StateId, Tone> = {
  completed: 'good',
  known_explanation: 'good',
  discrepancy: 'attention',
  missing_evidence: 'attention',
  technical_failure: 'attention',
  not_yet_due: 'quiet',
  not_applicable: 'quiet',
}

/** The chip of one of the seven outcomes, in desk words. */
export const stateChip = (state: StateId): Chip => ({ label: capital(STATE_LABEL[state]), tone: STATE_TONE[state] })

/** A borrow line that has no limit to be judged against: with no limit set the check has no rule, so the engine gives it no verdict, as missing evidence ("No limit set, no verdict."). */
export const hasNoLimit = (item: CheckItem): boolean => item.state === 'missing_evidence' && /\bno limit\b/i.test(item.notes ?? '')

export const GOOD = (label: string): Chip => ({ label, tone: 'good' })
export const ATTENTION = (label: string): Chip => ({ label, tone: 'attention' })
export const QUIET = (label: string): Chip => ({ label, tone: 'quiet' })

/** Where the agent stage stands, in a word: the agents ran, the notes are the saved run's, they are off or unavailable, they hit a limit, or they have not started. */
export function agentChip(record: AgentRecord): Chip {
  if (record.state === 'ran') return record.saved ? QUIET('Saved run') : GOOD('Agents ran')
  switch (record.state) {
    case 'off': return ATTENTION('Agents off')
    case 'unavailable': return ATTENTION('Agents unavailable')
    case 'over_budget': return ATTENTION('Over budget')
    case 'not_started': return QUIET('Agents not started')
  }
}

/** The checks of this machine without which the agents do not start. */
const NEEDED_TO_START = ['claude', 'version', 'signin', 'model', 'guard']

/** What stands in the way of starting the agents on this machine now, from the live check of the machine: the checks that need a fix. Empty when nothing does, and null while the machine has not been checked. */
export const startBlockers = (ready: Ready | null): ReadyCheck[] | null => (ready && ready.checks.length > 0 ? ready.checks.filter((c) => NEEDED_TO_START.includes(c.key) && c.level === 'fix') : null)

/** What the agent stage says of the last start, and what to do now. */
export const LAST_START = 'The last start did not go through'
export const CAN_START = 'The agents can start now: press Start.'

/** An "unavailable" record describes a start that is over, not where the agents stand now, once the live check of this machine finds nothing in the way. */
export const isEarlierAttempt = (record: AgentRecord, ready: Ready | null): boolean => record.state === 'unavailable' && startBlockers(ready)?.length === 0

/** "20:16 UTC", the time the record was written, or nothing when the server did not say. */
export const recordedAt = (record: AgentRecord): string => (record.at ? `${timeUtc(record.at).slice(0, 5)} UTC` : '')

/** The chip and the sentence for where the agent stage stands now: the record's own, or, for an earlier attempt, that the last start did not go through. */
export function agentStanding(record: AgentRecord, ready: Ready | null): { chip: Chip; text: string } {
  if (!isEarlierAttempt(record, ready)) return { chip: agentChip(record), text: record.reason }
  const when = recordedAt(record)
  return { chip: QUIET('Last attempt'), text: `${LAST_START}${when ? ` (at ${when})` : ''}. ${CAN_START}` }
}

/** Where the agent stage stands on the day, from the run: the agents ran, the notes are the saved run's, they are off or unavailable, hit a limit, or have not started. Null while there is no run to read. */
export const agentOf = (facts: { run: RunState | null }): AgentRecord | null => facts.run?.agent ?? null

/** "borrow_check.csv · line 5", or "lines 5, 6". It opens the first line in Files. */
export function fileCite(file: string, lines: number[]): Cite | undefined {
  const sorted = [...new Set(lines)].sort((a, b) => a - b)
  if (!sorted.length) return undefined
  return { text: `${file} · ${sorted.length === 1 ? 'line' : 'lines'} ${sorted.join(', ')}`, open: { file, line: sorted[0]! } }
}

/** The cite of an item in one file: every line of that file that backs it. */
export const citeOfItem = (item: CheckItem | undefined, file: string): Cite | undefined => fileCite(file, rowsOf(item, file).map((e: Evidence) => e.line))

export const cardOfItem = (item: CheckItem, text: string, file: string): ItemCard => ({
  key: item.item_id, chip: stateChip(item.state), title: subjectOf(item), text, cite: citeOfItem(item, file), ...(item.rule ? { trace: ruleEntry(item.rule) } : {}),
})

/** "service" words for a service such as order-router: "order router". */
export const serviceWords = (service: string): string => service.replace(/[-_]/g, ' ')

/** 2026-11-03 is a Tuesday. Dates are read as UTC days. */
export function weekdayOf(isoDate: string): string {
  const day = new Date(`${isoDate.slice(0, 10)}T00:00:00Z`).getUTCDay()
  return ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'][day] ?? ''
}

/** What was asked and what was approved on a broker's line of the borrow file, as numbers. A blank cell is null, never zero. */
export const figures = (item: CheckItem): { asked: number | null; approved: number | null } => ({
  asked: numberIn(cellOf(rowOf(item, 'borrow_check.csv'), 'RequestedBorrowDollars')),
  approved: numberIn(cellOf(rowOf(item, 'borrow_check.csv'), 'ApprovedBorrowDollars')),
})

/** Approved divided by requested, or null when a cell is empty or nothing was asked: a blank is never divided. */
export function ratioOf(item: CheckItem): number | null {
  const { asked, approved } = figures(item)
  return asked === null || approved === null || asked === 0 ? null : approved / asked
}

const REASON_MAX = 200

/** The reason the guard gave, whole, on one line, cut at a sensible length. One sentence when it gave none. */
export function reasonOf(detail: string | null | undefined): string {
  const flat = scrubPaths(detail ?? '').replace(/\s+/g, ' ').trim()
  if (!flat) return 'The guard gave no reason.'
  return flat.length > REASON_MAX ? `${flat.slice(0, REASON_MAX).trimEnd()}…` : flat
}

/** The time a run was judged at, when it is not the morning's own: the run of 14:15 under a clock of 07:45. */
export const otherTime = (facts: { run: RunState | null; clock: string | null }): string | null => {
  const at = facts.run?.run?.at
  return at && facts.clock && at !== facts.clock ? at : null
}
