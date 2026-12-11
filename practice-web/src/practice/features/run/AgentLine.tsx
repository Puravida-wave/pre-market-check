import type { AgentRecord } from '../../../shared/api/types'
import { agentStanding } from '../../happened/shared'
import { useSession } from '../../state/session'
import { Tag } from '../chapter/Tag'

/** Where the agent stage stands, with the server's one sentence: the agents ran, the notes are the saved run's, they are off, unavailable, over their limit or not started. A start that did not go through says so once this machine can start the agents. */
export function AgentLine({ agent }: { agent: AgentRecord }) {
  const ready = useSession((s) => s.ready)
  const { chip, text } = agentStanding(agent, ready)
  return (
    <p className="board-agents" aria-label="The agents">
      <Tag chip={chip} />
      <span>{text}</span>
    </p>
  )
}
