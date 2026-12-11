import type { TeamAgent } from '../../api/agents'
import { Said } from '../../components/Said'
import { countWords } from '../../lib/agentWords'
import { votesWords } from '../../lib/fleetWords'

/** What stands after an agent's state: the judge's votes, as the server read them; any other agent's calls so far, as the guard's log gave them. */
export function AgentFigure({ agent }: { agent: TeamAgent }) {
  if (agent.role === 'judge') {
    return <><span className="dx-rs-label">Votes</span> <Said words={agent.judging === null ? null : votesWords(agent.judging)} /></>
  }
  return <><span className="dx-rs-label">Calls</span> <Said words={countWords(agent.calls)} /></>
}
