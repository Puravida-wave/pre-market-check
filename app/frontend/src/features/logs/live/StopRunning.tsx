import type { Running } from '../../../api/live'
import { RunAgents } from '../../tools/RunAgents'
import { StopScheduler } from '../../tools/StopScheduler'

/**
 * Stop, for a process the server says can be stopped. It is the page's own Stop: the one of the agents for a run of the agents and for a recheck, which
 * the same call ends, and the scheduler's for the scheduler. Each asks the name it stops under, and what the server answers or refuses is said where every
 * tool says it, so a stop made here is the one the Run screen makes. A process the page has no stop for has none here.
 */
export function StopRunning({ running }: { running: Running }) {
  if (!running.can_stop) return null
  if (running.kind === 'scheduler') return <StopScheduler />
  return running.kind === 'agents' || running.kind === 'recheck' ? <RunAgents working /> : null
}
