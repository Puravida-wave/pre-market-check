import type { TeamAgent } from '../../../api/agents'
import { NotRecorded } from '../../../components/NotRecorded'
import { checkWords } from '../../../lib/fleetWords'

/** The checks of the engine that go to a helper's stream, one to a line, each by its id and its name as the evidence sheet has them. */
export function ChecksList({ agent }: { agent: TeamAgent }) {
  if (agent.checks.length === 0) return <NotRecorded />
  return <ul className="dx-fleet-list">{agent.checks.map((check) => <li key={check.id}>{checkWords(check)}</li>)}</ul>
}
