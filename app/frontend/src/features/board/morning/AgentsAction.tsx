import { RunAgents } from '../../tools/RunAgents'
import type { AgentsStatus } from './agentsStatus'

/**
 * The agents step's one action: Run the agents (with its confirm dialog) while they have not started, and Stop while they work and the server says
 * they may be stopped. Nothing otherwise.
 */
export function AgentsAction({ status }: { status: AgentsStatus }) {
  if (status.kind === 'start') return <RunAgents working={false} />
  return status.kind === 'running' && status.running.can_stop ? <RunAgents working /> : null
}
