import type { TeamAgent } from '../../../api/agents'
import { NotRecorded } from '../../../components/NotRecorded'
import { listedWords } from '../../../lib/agentWords'
import { checksWords } from '../../../lib/fleetWords'
import { Fact } from './Fact'
import { JudgeFacts } from './JudgeFacts'
import { RunFacts } from './RunFacts'

/**
 * The facts of an agent's node, by what it is: a helper's checks by name, then its model (which never breaks), tools and skills, then what only the
 * judge has (its votes and questions), or this run's figures for the others.
 */
export function AgentFacts({ agent }: { agent: TeamAgent }) {
  return (
    <dl className="dx-fleet-facts">
      {agent.role === 'helper' && <Fact label="Checks">{agent.checks.length === 0 ? <NotRecorded /> : checksWords(agent.checks)}</Fact>}
      <Fact label="Model"><span className="dx-nobreak">{agent.model}</span></Fact>
      <Fact label="Tools">{agent.tools}</Fact>
      <Fact label={agent.role === 'helper' ? 'Finding skills' : 'Skills'}>{listedWords(agent.skills)}</Fact>
      {agent.role === 'judge' ? <JudgeFacts agent={agent} /> : <RunFacts agent={agent} />}
    </dl>
  )
}
