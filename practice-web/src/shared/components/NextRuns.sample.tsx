import { NextRuns } from './NextRuns'

/** Copy this: when the system runs next: the job and the moment, in the schedule's own words. */
export function NextRunsSample() {
  return <NextRuns runs={[{ job: 'Pre-market run', at: '2026-12-09T07:00:00Z', local: 'Wed 9 Dec 07:00 UTC' }, { job: 'Close check', at: '2026-12-09T17:00:00Z' }]} />
}
