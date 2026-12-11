import { Spinner } from '@shared/components/Pills'
import type { TeamAgent } from '../../api/agents'
import { Said } from '../../components/Said'
import { agentHrefOf } from '../../lib/hash'
import { AgentFigure } from './AgentFigure'

/**
 * One agent in a step of the panel: its name, a link to its node in the fleet on Run (`#/run/agents/<name>`), where it stands in the server's word
 * (with the running mark while it works), and its calls so far or, for the judge, its votes. Nothing here is counted by the page.
 */
export function AgentLine({ agent }: { agent: TeamAgent }) {
  return (
    <li className="dx-rs-agent" data-state={agent.state ?? 'unknown'}>
      <a href={agentHrefOf(agent.name)}>{agent.name}</a>
      <span className="dx-rs-agent-state">{agent.state === 'working' && <Spinner />}<Said words={agent.state} /></span>
      <span className="dx-rs-agent-figure"><AgentFigure agent={agent} /></span>
    </li>
  )
}
