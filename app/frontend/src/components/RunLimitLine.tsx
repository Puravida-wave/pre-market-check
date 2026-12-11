import { joinNatural } from '@shared/lib/format'
import type { Controls } from '../api/controls'

/**
 * What one run of the agents is allowed, as the job card holds it: the figures exactly as sent. The amount is the text the server wrote for it in the
 * spend (`budget`), printed as it came. With none, the line says nothing of money: the spend says why.
 */
export function RunLimitLine({ limits, budget }: { limits: NonNullable<Controls['run_limits']>; budget: string | null }) {
  const allowed = [`${limits.max_turns} turns`, `${limits.max_minutes} minutes`]
  return <p>A run is allowed {joinNatural(budget === null ? allowed : [...allowed, budget])}. Model: {limits.model}.</p>
}
