import { within } from '@testing-library/react'
import type { AgentRunRecord, LogRow } from '../../../../api/logs'
import { aLogs, aRow, aRun } from '../../../../test/logRows'
import { anAgentsAtWork } from '../../../../test/agents'
import { atWork, part } from './fleetPage'

export const NAME = 'What the agents are doing now'

/** The read of the log that Run makes, as the fake server counts it: the day's timeline, newest first. */
export const LOGS = 'GET /api/logs?order=newest'

/** A call of the guard's log, as the timeline has it: who made it, what it did, and what the guard said. */
export const call = (n: number, at: string, text: string, guard: string, blocked = false): LogRow => aRow({
  n, at, source: 'calls', kind: 'ai', group: 'ai', who: 'Chief', text, blocked, result: blocked ? 'blocked' : 'allowed', reference: 'Bash',
  detail: { action: 'Bash', target: text, guard, receipt: null, used_in: null, read: null },
})

export const FIRST_RUN = aRun()
export const EARLIER = call(1, '2026-12-01T21:37:00Z', 'ran python3 -m premarket steps', 'allowed')
export const READ = call(2, '2026-12-01T21:50:00Z', 'ran python3 -m premarket run practice', 'allowed')
export const REFUSED = call(3, '2026-12-01T21:51:00Z', 'was blocked from running python3 -m premarket approve practice', 'Only a named person approves.', true)
export const LATER = call(4, '2026-12-01T21:52:00Z', 'ran python3 -m premarket cite practice', 'allowed')
export const THIS_RUN_ENDED: AgentRunRecord = aRun({
  started_at: '2026-12-01T21:49:00Z',
  finished_at: '2026-12-01T21:55:00Z',
  outcome: 'stopped',
  note: 'A person stopped it.',
})

export const rowsOf = () => within(part(NAME).getByRole('table')).getAllByRole('row').slice(1)
export const textOfRows = () => rowsOf().map((one) => within(one).getAllByRole('cell').map((cell) => cell.textContent))

/** What the server answers now: a test changes it as the run goes on. */
export const serving = { logs: aLogs(), agents: anAgentsAtWork(3), pipeline: atWork() }
export const live = {
  'GET /api/logs': () => ({ json: serving.logs }),
  'GET /api/agents': () => ({ json: serving.agents }),
  'GET /api/pipeline': () => ({ json: serving.pipeline }),
}
/**
 * The log as the server answers `order=newest`: the rows a test lists oldest first (the order they were made in) come back newest first, each keeping
 * its `n`, and the runs of the agents stay as they are, oldest first.
 */
export const withRows = (timeline: LogRow[], runs: AgentRunRecord[] = [FIRST_RUN]) => aLogs({ timeline: [...timeline].reverse(), agent_runs: runs })

