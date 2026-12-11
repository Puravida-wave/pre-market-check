import { EarlierRuns } from './EarlierRuns'

/** Copy this: the earlier runs of a day, newest first, each with the time of day it judged the markets at. */
export function EarlierRunsSample() {
  return <EarlierRuns history={[{ run_id: 'run-2', started_at: '2026-12-08T07:45:00Z', phase: 'done', at: '07:45' }, { run_id: 'run-1', started_at: '2026-12-08T07:10:00Z', phase: 'done', at: null }]} />
}
