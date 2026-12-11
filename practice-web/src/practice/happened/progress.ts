import type { ActivityEvent, ActivityKind } from '../../shared/api/types'
import { AGENT_TAKES } from '../chapters/content'
import { actorLabel, firstSentence, isBlocked, isHeld, timeUtc } from '../../shared/lib/format'
import { scrubPaths } from '../../shared/lib/paths'
import { agentFailure } from './agentFailure'
import { ATTENTION, CAN_START, GOOD, LAST_START, QUIET, agentChip, agentOf, agentStanding, capitalNumber, isEarlierAttempt, recordedAt } from './shared'
import { isTodo, type Facts, type Happened, type ItemCard, type Result } from './types'

const KIND_WORD: Record<ActivityKind, string> = {
  command: 'Ran', read: 'Read', search: 'Searched', write: 'Wrote', delegate: 'Handed on', blocked: 'Blocked', say: 'Said', decision: 'Decided', start: 'Started', finish: 'Finished',
}

/** What the agent did last on the day, newest last. A call the guard stopped, and a run the stop check held, are not progress. */
const latestWork = (events: ActivityEvent[], day: string, count = 3): ActivityEvent[] =>
  events.filter((e) => e.scenario === day && !isBlocked(e) && !isHeld(e)).slice(-count)

const eventCard = (e: ActivityEvent): ItemCard => ({
  key: String(e.seq), chip: QUIET(KIND_WORD[e.kind]), title: actorLabel(e.actor), text: firstSentence(scrubPaths(e.text), 110).head, cite: { text: `activity log · ${timeUtc(e.ts)}` },
})

/** The agent at work on the day, from the activity feed. Null when it is not working. */
export function working(facts: Facts): Result | null {
  if (!facts.agent?.running || facts.agent.scenario !== facts.day) return null
  return { chip: QUIET('Running'), headline: `The agents are working. It takes ${AGENT_TAKES}.`, cards: latestWork(facts.activity, facts.day).map(eventCard), notes: [] }
}

/** The agent wrote its findings for the day and is not working any more. */
export const hasFinished = (facts: Facts): boolean => Boolean(facts.run?.findings) && !facts.agent?.running

/** Files the failed line of the path check says were quoted and never opened: "context/handover.md", without the day's folder. */
const unopenedFiles = (detail: string): string[] => [...new Set([...detail.matchAll(/inputs\/[^/\s,():]+\/([^\s,():]+)/g)].map((m) => m[1]!))]

/** The answers of the saved run: what the number check says of its findings. Out of date is its own result, neither right nor wrong. */
function answersCard(run: Facts['run']): ItemCard {
  const check = run?.citation_check
  if (check?.status === 'pass') return { key: 'answers', chip: GOOD('Right'), title: 'The answers', text: 'The number check passed: every number is at its source.' }
  if (check?.status === 'out_of_date') return { key: 'answers', chip: QUIET('Out of date'), title: 'The answers', text: check.out_of_date?.sentence ?? '' }
  return { key: 'answers', chip: ATTENTION('Not right'), title: 'The answers', text: check ? 'The number check did not pass.' : 'The number check has not run on the saved run yet.' }
}

/** The path of the saved run: the lines of the path check that did not pass, from the check's own lines. Nothing is made up when the check has not run. */
function pathCard(run: Facts['run']): ItemCard {
  const path = run?.path
  if (!path) return { key: 'path', chip: QUIET('Not checked'), title: 'The path', text: 'The path check has not run on the saved run yet.' }
  const missed = path.checks.filter((c) => c.passed === false)
  if (!missed.length) return { key: 'path', chip: GOOD('Every step taken'), title: 'The path', text: 'It opened every file it cited before it wrote the findings.' }
  const never = missed.find((c) => c.id === 'read_before_claiming')
  const files = never ? unopenedFiles(never.detail) : []
  const text = files.length
    ? `One step was missed: it quoted ${files.join(' and ')} and never opened ${files.length === 1 ? 'it' : 'them'}.`
    : `${missed.length === 1 ? 'One step was' : `${capitalNumber(missed.length)} steps were`} missed: ${missed.map((c) => firstSentence(scrubPaths(c.label), 120).head.replace(/\.$/, '')).join('; ')}.`
  return { key: 'path', chip: ATTENTION(missed.length === 1 ? 'One step missed' : `${capitalNumber(missed.length)} steps missed`), title: 'The path', text }
}

/**
 * The saved run, once loaded, shows two results side by side: the answers (the number check) and the path (the check of what was opened and in which order).
 * Both are read from the run, so they stay true after a reload of the page and after a setting moves: the same findings are then out of date.
 */
export function finishedResult(facts: Facts): Result {
  const findings = facts.run?.findings?.findings.length ?? 0
  const drafts = facts.run?.drafts.length ?? 0
  if (agentOf(facts)?.saved) {
    return {
      chip: QUIET('Saved run'),
      headline: `The saved run is loaded: ${findings} findings and ${drafts} drafts.`,
      detail: 'Your own agents did not run. These are the notes of the same morning, run before.',
      cards: [answersCard(facts.run), pathCard(facts.run)],
      notes: [],
    }
  }
  return { chip: GOOD('Done'), headline: `The agents have finished: ${findings} findings and ${drafts} drafts.`, cards: [], notes: [] }
}

/** The last attempt to run the agent failed: what happened, the agent's own last line, and what to do. Null when it did not. */
function failedResult(facts: Facts): Result | null {
  const failure = agentFailure(facts.agent, facts.day)
  if (!failure) return null
  return {
    chip: ATTENTION('Failed'),
    headline: failure.headline,
    detail: failure.fix,
    cards: [{ key: 'failed', chip: ATTENTION('Failed'), title: 'What the lead agent said', text: failure.lastLine, cite: { text: `exit code ${failure.exitCode}` } }],
    notes: [],
  }
}

/** The agent stage is switched off, could not run, or hit its limit: the server's sentence says which. Null when it ran, has not started, or nothing is known yet. */
function stageResult(facts: Facts): Result | null {
  const record = agentOf(facts)
  if (!record || (record.state !== 'off' && record.state !== 'unavailable' && record.state !== 'over_budget')) return null
  if (isEarlierAttempt(record, facts.ready)) {
    const when = recordedAt(record)
    return {
      chip: QUIET('Last attempt'),
      headline: LAST_START,
      detail: CAN_START,
      cards: [{ key: 'last-attempt', chip: QUIET('Recorded'), title: 'What it said then', text: record.reason, cite: when ? { text: `at ${when}` } : undefined }],
      notes: [],
    }
  }
  return { chip: agentChip(record), headline: record.reason, detail: 'The findings of code are on the board, each marked not looked into yet.', cards: [], notes: [] }
}

/** The agent stage's own words for where it stands, or that the last start did not go through. Empty before there is a record. */
export const stageWords = (facts: Facts): string => {
  const record = agentOf(facts)
  return record ? agentStanding(record, facts.ready).text : ''
}

/** How the last attempt to run the agent ended, when it did not finish well: it failed, or the agent stage is off, unavailable or over its limit. Null otherwise. */
export const attemptResult = (facts: Facts): Result | null => failedResult(facts) ?? stageResult(facts)

/** The last attempt ended without a result. */
export const endedEarly = (facts: Facts): 'failed' | 'stage' | null => (failedResult(facts) ? 'failed' : stageResult(facts) ? 'stage' : null)

/** A result with nothing to show yet, after a failed attempt, says so plainly: it never asks for Start without it. */
export const orAttempt = (facts: Facts, result: Happened): Happened => (isTodo(result) ? attemptResult(facts) ?? result : result)
