import { plural } from '@shared/lib/format'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { StoryTime } from '../../components/StoryTime'
import type { LastRun, RunLimits, Spend } from './types'
import { runAgainstLimits } from './usageWords'

/** What the last run used, set beside what it was allowed, the amount as the server wrote it. A limit nobody set is not made up. */
const againstLimits = (spend: Spend, last: LastRun, limits: RunLimits | null): string => runAgainstLimits(
  { turns: last.turns, time: last.minutes === null ? null : `${last.minutes} min`, cost: last.cost_usd },
  { turns: limits?.max_turns ?? null, minutes: limits?.max_minutes ?? null, usd: spend.budget_per_run_usd },
)

/**
 * What the runs have cost, from the server's own count of them: the server's sentence for how the usage stands, and, when there are runs, how many,
 * the total and the last run against what it was allowed. With no run the sentence says so and nothing is said twice. A cost nobody recorded reads
 * "not recorded", never 0 and never blank. The cost is Claude Code's estimate, not a bill.
 */
export function SpendLines({ spend, limits }: { spend: Spend; limits: RunLimits | null }) {
  const { last } = spend
  return (
    <>
      <p>{spend.usage.sentence}</p>
      {spend.runs > 0 && <p>{plural(spend.runs, 'run')} on record. Total cost: {spend.total_usd ?? NOT_RECORDED}.</p>}
      {last === null
        ? spend.runs > 0 && <p className="dx-none">The last run is not on record.</p>
        : (
          <p>
            Last run (<StoryTime at={last.at} />, {last.outcome}): {againstLimits(spend, last, limits)}. Claude Code&apos;s estimate, not a bill.
          </p>
        )}
    </>
  )
}
