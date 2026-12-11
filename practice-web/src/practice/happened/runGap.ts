import type { AgentStatus, RunState } from '../../shared/api/types'
import { agentFailure } from './agentFailure'
import { agentOf, recordedAt } from './shared'

/** A run that has the agents' findings: only that has something to read, to check, to decide or to score. */
export const hasFindings = (run: RunState | null): boolean => (run?.findings?.findings.length ?? 0) > 0

/**
 * Why a task that reads the full run has nothing to read. The run was never started. Or the agents are working on it now, in this app. Or a start is
 * on record that left no findings: `reason` is the server's own sentence for it, `at` is when the server wrote it ("12:36 UTC", or nothing), and
 * `open` says the record is of a start that has not ended, so something outside this app may still be working on it.
 */
export type RunGap = { kind: 'not_started' } | { kind: 'working' } | { kind: 'attempt'; reason: string; at: string; open: boolean }

/** What is said of a run that ended and left nothing, when the server's sentence does not say it. */
const NO_FINDINGS = "The agents' last run ended without findings."

/**
 * What stands between a task and the findings it reads, on the day. Null once the findings are there, the agents' own or the saved run's, and null
 * while the run of the day has not been read: the page says nothing it does not know. The server's record of the day counts before what this app
 * remembers: it also knows of a start from another terminal, and of one made before the app was started again.
 */
export function runGap(facts: { run: RunState | null; agent: AgentStatus | null; day: string }): RunGap | null {
  if (!facts.run || hasFindings(facts.run)) return null
  if (facts.agent?.running && facts.agent.scenario === facts.day) return { kind: 'working' }
  const record = agentOf(facts)
  // A record with a time was written by a start. Without one the server is only saying that nothing has been asked for.
  const open = record?.state === 'not_started' && Boolean(record.at)
  if (record && (open || record.state !== 'not_started')) return { kind: 'attempt', reason: record.state === 'ran' ? NO_FINDINGS : record.reason || NO_FINDINGS, at: recordedAt(record), open }
  const failure = agentFailure(facts.agent, facts.day)
  return failure ? { kind: 'attempt', reason: `${failure.headline}.`, at: '', open: false } : { kind: 'not_started' }
}
