import type { ScheduledRun } from '../api/types'
import { timeOf } from '../lib/systemStatus'

/** When the system runs next: the job and the moment, in the schedule's own words. */
export function NextRuns({ runs }: { runs: ScheduledRun[] }) {
  return (
    <ol className="plain-list">
      {runs.slice(0, 5).map((r, i) => <li key={`${r.at}-${i}`}><b>{r.job}</b> <span className="mono">{r.local ?? timeOf(r)}</span></li>)}
    </ol>
  )
}
