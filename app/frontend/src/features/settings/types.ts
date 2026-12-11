import type { Controls } from '../../api/controls'

// The parts of GET /controls that Settings draws, each named from the answer itself: the page has no copy of a type the server owns.
export type Limit = NonNullable<Controls['limits']>[number]
export type Wall = NonNullable<Controls['harness']>[number]
export type JobCard = NonNullable<Controls['job_card']>
export type RunLimits = NonNullable<Controls['run_limits']>
export type Spend = NonNullable<Controls['spend']>
export type LastRun = NonNullable<Spend['last']>
