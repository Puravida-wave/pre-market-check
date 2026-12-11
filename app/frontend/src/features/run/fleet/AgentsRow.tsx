import type { TeamAgent } from '../../../api/agents'
import { AgentNode } from './AgentNode'

interface AgentsRowProps {
  agents: readonly TeamAgent[]
  /** What the server did not list, in words: "The server listed no helper subagent." */
  none: string
  onOpen: (agent: TeamAgent) => void
}

/** The agents of one kind, side by side as the room allows: each a node. With none listed, the server's silence is said, and no node is made up. */
export function AgentsRow({ agents, none, onOpen }: AgentsRowProps) {
  if (agents.length === 0) return <p className="dx-none">{none}</p>
  return (
    <div className="dx-fleet-agents">
      {agents.map((agent) => <AgentNode key={agent.name} agent={agent} onOpen={onOpen} />)}
    </div>
  )
}
