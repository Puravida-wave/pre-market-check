import type { AgentRole } from '../../api/agents'
import { teamStoppable } from '../../api/agents'
import { ReadingLine } from '../../components/ReadingLine'
import { RunAgentsButton } from '../tools/RunAgentsButton'
import { AgentLine } from './AgentLine'
import type { StepExtras } from './stepExtras'

interface StepAgentsProps {
  role: AgentRole
  extras: StepExtras
  /** Whether this is the step that starts the agents: the lead's. */
  starts: boolean
}

/**
 * The agents that stand in a step: the lead at the lead's step, the four helper subagents at the helpers', the judge at the judge's, each with where it
 * stands and the way to its node in the fleet on Run. The lead's step offers Run the agents when the evidence sheet is ready, and Stop while they work:
 * one button, as Run draws it, and only once the team is read: without it the page cannot tell whether they work. What the server could not read is
 * said in its own words.
 */
export function StepAgents({ role, extras, starts }: StepAgentsProps) {
  const { team } = extras
  const working = team.data !== undefined && teamStoppable(team.data)
  const agents = team.data === undefined ? [] : team.data.agents.filter((agent) => agent.role === role)
  return (
    <div className="dx-rs-agents">
      <ReadingLine query={team} what="the agents" />
      {agents.length > 0 && <ul>{agents.map((agent) => <AgentLine key={agent.name} agent={agent} />)}</ul>}
      {starts && team.data !== undefined && (extras.evidenceReady || working) && <RunAgentsButton working={working} onAsk={extras.onAsk} />}
    </div>
  )
}
