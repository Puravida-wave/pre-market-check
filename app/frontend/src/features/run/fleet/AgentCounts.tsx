import type { TeamAgent } from '../../../api/agents'
import { Said } from '../../../components/Said'
import { countWords } from '../../../lib/agentWords'

/** What the guard's log gave of an agent this run: its calls and how many it refused, as given; a count that is null is not recorded. */
export function AgentCounts({ agent }: { agent: TeamAgent }) {
  return <><Said words={countWords(agent.calls)} /> calls, <Said words={countWords(agent.refused)} /> refused</>
}
