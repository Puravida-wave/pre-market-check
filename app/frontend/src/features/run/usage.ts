import { NOT_RECORDED } from '../../components/NotRecorded'

/**
 * What was used against what was allowed, in the server's own figures: "41 of 100 turns". A figure the record does not hold reads "not recorded". The
 * used part is text, so it can be a time as people read it ("12 min 05 s").
 */
export function against(used: string | null, allowed: number | null, unit: string, label: string): string {
  if (used === null) return `${label} ${NOT_RECORDED}`
  return allowed === null ? `${used} ${unit} (the limit is ${NOT_RECORDED})` : `${used} of ${allowed} ${unit}`
}

/** A figure of a run against its limit, both as the server wrote them: "12 min of 30 min", "12 min (the limit is not recorded)", "time not recorded". */
function figure(label: string, used: string | null, allowed: string | null): string {
  if (used === null) return `${label} ${NOT_RECORDED}`
  return allowed === null ? `${used} (the limit is ${NOT_RECORDED})` : `${used} of ${allowed}`
}

interface Used {
  turns: number | null
  /** The time the run took, in the words the record gave it in ("12 min"), or null. */
  time: string | null
  /** The cost, as the code behind `premarket usage` wrote it, or null. */
  cost: string | null
}

interface Allowed {
  turns: number | null
  /** The time its limits gave it, in the same words as the time used ("30 min"), or null. */
  time: string | null
  /** What a run is allowed in money, as the server wrote it: printed as it came. */
  usd: string | null
}

/**
 * "41 of 100 turns, 12 min of 30 min, $2.33 of $10.00": a run against what it was allowed, each figure as the server sent it, in its own words and unit.
 * Nothing is converted, summed or formatted.
 */
export function runAgainstLimits(run: Used, allowed: Allowed): string {
  const turns = against(run.turns === null ? null : String(run.turns), allowed.turns, 'turns', 'turns')
  return [turns, figure('time', run.time, allowed.time), figure('cost', run.cost, allowed.usd)].join(', ')
}
