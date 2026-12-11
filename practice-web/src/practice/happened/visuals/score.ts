import type { AnswerKey, ExpectedFinding, Finding, RunState, ScoreLine as ScorerLine } from '../../../shared/api/types'
import { capital } from '../../../shared/lib/format'
import { STATE_LABEL } from '../../../shared/lib/states'
import { changedFor } from '../chapter7'
import type { Facts } from '../types'
import { capitalNumber } from '../shared'
import type { ChangeVisual, ScoreLine, ScoreVisual } from './types'

/** The finding that covers an expected line, the way the scorer picks it: one that shares an item, preferring the right outcome. */
function covering(findings: Finding[], expected: ExpectedFinding): Finding | undefined {
  const wanted = new Set(expected.item_ids_any)
  const candidates = findings.filter((f) => (f.item_ids ?? []).some((id) => wanted.has(id)))
  return candidates.find((f) => f.state === expected.state) ?? candidates[0]
}


function lineOf(expected: ExpectedFinding, findings: Finding[], behind: Set<string>): ScoreLine {
  const found = covering(findings, expected)
  const owner = expected.owner_contains ?? ''
  const ok = found?.state === expected.state
  return {
    label: expected.name,
    found: found !== undefined,
    outcome: { ok, expected: capital(STATE_LABEL[expected.state]), outOfDate: !ok && found !== undefined && behind.has(found.finding_id) },
    owner: { ok: owner === '' ? found !== undefined : (found?.owner ?? '').toLowerCase().includes(owner.toLowerCase()), expected: owner || 'any owner' },
  }
}

const countOf = (lines: ScorerLine[], label: RegExp): string => {
  const line = lines.find((l) => label.test(l.label))
  return line ? `${line.got} of ${line.of}` : ''
}

/**
 * Each line of the answer key against the run: found, the right outcome, the right owner. Drawn only when the scorer counted the answer key: pressed
 * before the answers are written, Score scores the checks alone and leaves no count of the key, so there is nothing to draw.
 */
export function scoreVisual(run: RunState | null, key: AnswerKey | null): ScoreVisual | null {
  const check = run?.citation_check
  const behind = new Set(check?.status === 'out_of_date' ? check.out_of_date?.findings.map((f) => f.finding_id) : [])
  const lines = key && run?.findings ? key.expected_findings.map((e) => lineOf(e, run.findings!.findings, behind)) : []
  const scored = run?.scorecard?.lines ?? []
  const totals = { found: countOf(scored, /^findings covered/i), outcome: countOf(scored, /^states right/i), owner: countOf(scored, /^owners right/i) }
  if (!totals.found || !totals.outcome || !totals.owner) return null
  const ticks = (pick: (l: ScoreLine) => boolean) => lines.filter(pick).length
  const summary = lines.length
    ? `${capitalNumber(lines.length)} ${lines.length === 1 ? 'line' : 'lines'} in your answer key. Found: ${ticks((l) => l.found)}. Right outcome: ${ticks((l) => l.outcome.ok)}.${ticks((l) => l.outcome.outOfDate) ? ` Out of date: ${ticks((l) => l.outcome.outOfDate)}.` : ''} Right owner: ${ticks((l) => l.owner.ok)}. The scorer says found ${totals.found}, outcome ${totals.outcome}, owner ${totals.owner}.`
    : `The scorer says found ${totals.found}, outcome ${totals.outcome}, owner ${totals.owner}.`
  return { kind: 'score', lines, totals, summary }
}

/** What changed between the two runs: the clock, and the item that went from not yet due to open. */
export function changeVisual(facts: Facts): ChangeVisual | null {
  const changed = changedFor(facts)
  if (!changed) return null
  const before = facts.clock ?? 'the earlier run'
  const after = facts.run?.run?.at || facts.taskClock
  return {
    kind: 'change',
    name: changed.name,
    before: { clock: before, label: capital(changed.before) },
    after: { clock: after, label: changed.blocking ? 'Blocking' : capital(changed.after), blocking: changed.blocking },
    owner: changed.owner,
    summary: `${changed.name} at ${before} was ${changed.before}. At ${after} it is ${changed.blocking ? 'blocking' : changed.after}. Owner: ${changed.owner}.`,
  }
}
