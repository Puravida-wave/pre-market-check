import { BORROW_LIMIT_SETTING, RECHECK_SETTING } from '../chapters/content'
import { settingNamed } from '../happened/chapter2'
import { itemShowsLimit } from '../happened/chapter3'
import { isScored } from '../happened/chapter7'
import { CHECK, itemOf } from '../happened/evidence'
import type { Facts } from '../happened/types'
import { isBlocked } from '../../shared/lib/format'

/** The seven things the system has guaranteed once the morning is built, in the order the rail lists them. */
type GuaranteeId = 'read' | 'blanks' | 'sums' | 'sources' | 'locked' | 'rechecked' | 'scored'

interface Guarantee {
  id: GuaranteeId
  label: string
}

export const GUARANTEES: Guarantee[] = [
  { id: 'read', label: 'Shows what it read' },
  { id: 'blanks', label: 'Blanks never become zero' },
  { id: 'sums', label: 'Sums in code, your limit' },
  { id: 'sources', label: 'Every claim has a source' },
  { id: 'locked', label: "Can't approve or send" },
  { id: 'rechecked', label: 'Numbers rechecked, you decide' },
  { id: 'scored', label: 'Scored against your answers' },
]

/** The rules, each read from real state: a run, a setting, the activity log, a decision, a score. Never from a click. */
const RULES: Record<GuaranteeId, (facts: Facts) => boolean> = {
  read: ({ run }) => Boolean(run?.run && run.checks.length),
  // The blank is UBS's, and the person has chosen when to look at it again, under a name: chapter 2's own work, not only a run that was read.
  blanks: ({ run, settings }) => itemOf(run, `${CHECK.borrow}:UBS`)?.state === 'missing_evidence' && settingNamed(settings, RECHECK_SETTING) !== undefined,
  sums: ({ run, settings }) => {
    const limit = settingNamed(settings, BORROW_LIMIT_SETTING)
    return limit?.value != null && itemShowsLimit(itemOf(run, `${CHECK.borrow}:J.P. Morgan`), limit.value)
  },
  // Every finding of the agent's run names the file and line it came from.
  sources: ({ run }) => {
    const findings = run?.findings?.findings ?? []
    return findings.length > 0 && findings.every((f) => (f.citations?.length ?? 0) > 0)
  },
  locked: ({ activity }) => activity.some(isBlocked),
  rechecked: ({ run }) => run?.citation_check?.ok === true && run.drafts.some((d) => (d.decision?.by ?? '').trim() !== ''),
  scored: ({ run, answerKey }) => isScored(run, answerKey !== null),
}

export type Earned = Record<GuaranteeId, boolean>

export function earned(facts: Facts): Earned {
  return Object.fromEntries(GUARANTEES.map((g) => [g.id, RULES[g.id](facts)])) as Earned
}

export const allEarned = (facts: Facts): boolean => Object.values(earned(facts)).every(Boolean)

/** The line under the list: how many are ticked, and "All seven ticked" when they all are. */
export function builtSummary(state: Earned): string {
  const count = Object.values(state).filter(Boolean).length
  return count === GUARANTEES.length ? 'All seven ticked' : `${count} of ${GUARANTEES.length} ticked`
}
