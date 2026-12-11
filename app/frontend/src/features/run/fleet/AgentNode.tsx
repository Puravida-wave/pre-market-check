import { useId } from 'react'
import type { TeamAgent } from '../../../api/agents'
import { WhoMark } from '../../../components/WhoMark'
import { ROLE_LABEL } from '../../../lib/fleetWords'
import { AgentFacts } from './AgentFacts'
import { AgentState } from './AgentState'

interface AgentNodeProps {
  agent: TeamAgent
  /** The agent's node was pressed: its whole row opens in the panel on the right. */
  onOpen: (agent: TeamAgent) => void
}

/**
 * One agent of the fleet, as one button over the whole node: its name, what kind of agent it is in the owner's words, its model, tools, skills and what
 * only its kind has (a helper's checks, the judge's votes and questions), this run's figures and where it stands. It is marked as AI, as in the steps.
 */
export function AgentNode({ agent, onOpen }: AgentNodeProps) {
  const id = useId()
  return (
    <article className="dx-fleet-node" data-role={agent.role} data-state={agent.state ?? 'unknown'} aria-labelledby={id}>
      <header>
        <WhoMark who="agent" />
        <span className="dx-fleet-kind">{ROLE_LABEL[agent.role]}</span>
      </header>
      <h3 id={id}>
        <button type="button" className="dx-fleet-open dx-fleet-stretch" onClick={() => onOpen(agent)}>{agent.name}</button>
      </h3>
      <AgentState agent={agent} />
      <AgentFacts agent={agent} />
    </article>
  )
}
