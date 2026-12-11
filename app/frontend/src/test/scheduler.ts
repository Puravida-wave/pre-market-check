// What GET /scheduler answers, key for key as the server sends it (contract/real/scheduler-ready.scheduler.json). A test changes a part with a patch.
import type { Scheduler } from '../api/scheduler'

/** A scheduler that is off, with two jobs and the next one due on the morning of the 5th. */
export const aScheduler = (scheduler: Partial<Scheduler> = {}): Scheduler => ({
  running: false,
  ours: false,
  started_at: null,
  started_by: null,
  jobs: [
    { name: 'pre-open', at: '07:00', steps: ['run'], starts_agents: false, max_budget_usd: null },
    { name: 'agents', at: '07:20', steps: ['agent'], starts_agents: true, max_budget_usd: '$5.00' },
  ],
  next: [{ job: 'pre-open', at: '2026-11-05T07:00:00Z', local: 'Thu 5 Nov 07:00 UTC' }],
  last: [],
  is_example: false,
  timezone: 'UTC',
  problem: null,
  ...scheduler,
})
