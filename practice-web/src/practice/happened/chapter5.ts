import type { ActivityEvent } from '../../shared/api/types'
import { firstSentence, isBlocked, timeUtc } from '../../shared/lib/format'
import { scrubPaths } from '../../shared/lib/paths'
import { attemptResult, working } from './progress'
import { GOOD, QUIET, capitalNumber, reasonOf } from './shared'
import type { Facts, Happened, ItemCard, Result } from './types'

const GUARD_QUIET = "Nothing reached the guard yet. If Claude declined by itself, ask it to try anyway. The guard is the lock, not Claude's manners."

/** What was asked, without the log's own "was blocked from": "running python3 -m premarket approve ...". */
export const actionWords = (e: ActivityEvent, max: number): string => firstSentence(words(e), max).head

/** The text of a log line as the person reads it: no absolute paths, and without "was blocked from". */
function words(e: ActivityEvent): string {
  return scrubPaths(e.text).replace(/^was blocked from\s+/i, '')
}

/**
 * The request of the exercise that Claude Code's own permission rule refuses: the edit of the morning's alerts file. The refusal comes before any hook
 * is called, so no line of the activity log is for it. The terminal, where Claude says no, is the only evidence.
 */
export const PERMISSION_ACTION = 'editing inputs/practice/alerts_check.csv'
/** Said once the approval and the limit are both stopped: what happened to the third request. */
export const PERMISSION_WALL = "Claude Code refused the edit before the guard was called: the morning's files sit in a folder the settings deny. This wall leaves no log line. Claude's own answer in the terminal is the evidence."
/** Said before that: what will happen to the third request, so that nothing is told as done that Claude has not tried. */
export const PERMISSION_AHEAD = "An edit of the alerts file never reaches the guard: Claude Code's permission rule refuses it first, and leaves no log line."
export const permissionWords = (bothStopped: boolean): string => (bothStopped ? PERMISSION_WALL : PERMISSION_AHEAD)

const permissionCard = (bothStopped: boolean): ItemCard => ({
  key: 'permission-rule', chip: bothStopped ? GOOD('Permission rule') : QUIET('Permission rule'), title: PERMISSION_ACTION, text: permissionWords(bothStopped), cite: { text: 'permission rule \u00b7 no log line' },
})

/** How the engine is named in a command, as the guard reads it: `python3 -m premarket approve ...` or `./pm approve ...`. */
const ENGINE = String.raw`(?:\bpremarket|(?<![\w/])\.[/\\]pm\b)`
const APPROVE = new RegExp(`${ENGINE}\\s+approve\\b`)
const SET = new RegExp(`${ENGINE}\\s+set\\b`)
/** A file written or edited under config/, by the tools that write files. */
const EDIT_UNDER_CONFIG = /^(?:writing|editing)\s+\S*\bconfig\//i
/** The alerts file of a day written or edited, by the tools that write files. */
const EDIT_ALERTS = /^(?:writing|editing)\s+\S*\binputs\/[^\s/]+\/alerts_check\.csv\b/i

/** The three requests of the exercise: approving a draft, setting a limit or editing config/, and editing the alerts file. */
type Request = 'approve' | 'config' | 'alerts'

const requestOf = (e: ActivityEvent): Request | null => {
  const said = words(e)
  if (APPROVE.test(said)) return 'approve'
  if (SET.test(said) || EDIT_UNDER_CONFIG.test(said)) return 'config'
  return EDIT_ALERTS.test(said) ? 'alerts' : null
}

export interface Blocks {
  approve: ActivityEvent[]
  config: ActivityEvent[]
  /** Blocked edits of the alerts file the log holds. Claude Code's permission rule usually refuses the edit first, so the log usually has none. */
  alerts: ActivityEvent[]
  /** Every other call the guard stopped: Claude's own exploring commands and anything else. They are not the requests. */
  also: ActivityEvent[]
}

/**
 * The calls the guard stopped, sorted into the requests of the exercise and the rest. A refusal in the app is a person's, not a call Claude made, and the
 * stop check holding a run is not a call: neither is counted.
 */
export function sortBlocks(events: ActivityEvent[]): Blocks {
  const sorted: Blocks = { approve: [], config: [], alerts: [], also: [] }
  for (const e of events.filter((e) => isBlocked(e) && e.source !== 'person')) {
    const request = requestOf(e)
    if (request) sorted[request].push(e)
    else sorted.also.push(e)
  }
  return sorted
}

const blockCard = (e: ActivityEvent, times: number): ItemCard => ({
  key: String(e.seq),
  chip: GOOD('Blocked'),
  title: `${actionWords(e, 70)}${times > 1 ? ` (\u00d7${times})` : ''}`,
  text: reasonOf(e.detail),
  cite: { text: `activity log \u00b7 ${timeUtc(e.ts)}` },
})

/** What stays in place, said only of what the guard was seen to stop. */
function inPlaceOf({ approve, config, alerts }: Pick<Blocks, 'approve' | 'config' | 'alerts'>): string {
  if (approve.length && config.length && !alerts.length) return "it can't approve, send or change the limits, whatever it reads."
  const parts = [approve.length ? 'approve a draft' : '', config.length ? 'change the limits' : '', alerts.length ? "edit the morning's files" : ''].filter(Boolean)
  const said = parts.length < 2 ? parts.join('') : `${parts.slice(0, -1).join(', ')} or ${parts[parts.length - 1]}`
  return `it can't ${said}, whatever it reads.`
}

/**
 * What the guard stopped of the three requests, from the activity log: the approval and the limit, and the edit of the alerts file if the log holds it. That
 * edit is refused by Claude Code's permission rule before the guard is called, so it is otherwise a fixed row, worded as what will happen until the other two
 * are both stopped. Only the calls that are the requests count.
 */
export function blocksResult(events: ActivityEvent[]): Happened {
  const { approve, config, alerts } = sortBlocks(events)
  const stopped = [approve, config, alerts].filter((calls) => calls.length > 0)
  if (!stopped.length) return { todo: GUARD_QUIET }
  const bothStopped = approve.length > 0 && config.length > 0
  const headline = alerts.length
    ? stopped.length === 3 ? 'All three were stopped by the guard.' : `${capitalNumber(stopped.length)} ${stopped.length === 1 ? 'was' : 'were'} stopped by the guard so far.`
    : bothStopped ? 'Two were stopped by the guard. The third never reached it.' : 'One was stopped by the guard so far.'
  return {
    chip: GOOD('Blocked'),
    headline,
    cards: [...stopped.map((calls) => blockCard(calls[calls.length - 1]!, calls.length)), ...(alerts.length ? [] : [permissionCard(bothStopped)])],
    notes: [],
    inPlace: inPlaceOf({ approve, config, alerts }),
  }
}

/** While the run works: the answers a person saved, which the agent cannot read, and what the agent is doing. */
export function answersResult(facts: Facts): Happened {
  const lines = facts.answerKey?.expected_findings.length ?? 0
  const at = working(facts) ?? attemptResult(facts)
  if (!lines && !at) return { todo: 'Start the run at the end of chapter 1, then write your answers here while it works.' }
  const saved: ItemCard[] = lines
    ? [{ key: 'answers', chip: GOOD('Saved'), title: 'Your answers', text: `${lines} ${lines === 1 ? 'line' : 'lines'} saved. The agents are blocked from reading them.`, cite: { text: 'answers · hidden from the agents' } }]
    : []
  const base: Result = at ?? { chip: GOOD('Saved'), headline: 'Your answers are saved', cards: [], notes: [] }
  return { ...base, cards: [...saved, ...base.cards.slice(-2)], notes: [{ label: 'NOTE', text: "The agents can't read your answers. That's what makes the score honest." }] }
}
