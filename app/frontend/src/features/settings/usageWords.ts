import { NOT_RECORDED } from '../../components/NotRecorded'

/**
 * What was used against what was allowed, in the server's own figures: "41 of 100 turns". A figure the record does not hold reads "not recorded". The
 * used part is text, so that it can be a time as people read it.
 */
function against(used: string | null, allowed: number | null, unit: string): string {
  if (used === null) return `${unit} ${NOT_RECORDED}`
  return allowed === null ? `${used} ${unit} (the limit is ${NOT_RECORDED})` : `${used} of ${allowed} ${unit}`
}

interface Used {
  turns: number | null
  /** The time the run took, with the unit the record gave it ("12 min"), or null. */
  time: string | null
  /** The cost, as the code behind `premarket usage` wrote it, or null. */
  cost: string | null
}

interface Allowed {
  turns: number | null
  minutes: number | null
  /** What a run is allowed in money, as the server wrote it: printed as it came. */
  usd: string | null
}

/**
 * "41 of 100 turns, 12 min (the limit is 30 minutes), $2.33 of $10.00": a run against what it was allowed, each figure as the server sent it, in its
 * own unit. Nothing is converted, and no amount is formatted.
 */
export function runAgainstLimits(run: Used, allowed: Allowed): string {
  const cost = run.cost === null
    ? `cost ${NOT_RECORDED}`
    : allowed.usd === null ? `${run.cost} (the limit is ${NOT_RECORDED})` : `${run.cost} of ${allowed.usd}`
  const limit = allowed.minutes === null ? NOT_RECORDED : `${allowed.minutes} minutes`
  const time = run.time === null ? `time ${NOT_RECORDED}` : `${run.time} (the limit is ${limit})`
  return [against(run.turns === null ? null : String(run.turns), allowed.turns, 'turns'), time, cost].join(', ')
}
