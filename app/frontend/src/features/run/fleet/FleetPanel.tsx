import type { Agents } from '../../../api/agents'
import { DetailPanel } from '../../../components/DetailPanel'
import { ROLE_LABEL } from '../../../lib/fleetWords'
import { AgentPanel } from './AgentPanel'
import { gateTitle, gatesOfTeam } from './fleet'
import { GatePanel } from './GatePanel'

/** What is open in the panel on the right: an agent, by its name, or a hook, by its key. Both are looked up in the answer as it stands. */
export type Target = { kind: 'agent'; name: string } | { kind: 'gate'; key: string }

/**
 * The agent or the hook that was pressed, in the shared panel: it stays in step with the team while the server answers again, and closes when what
 * it shows is no longer in the answer.
 */
export function FleetPanel({ team, target, onClose }: { team: Agents; target: Target | null; onClose: () => void }) {
  const agent = target?.kind === 'agent' ? (team.agents.find((one) => one.name === target.name) ?? null) : null
  const gate = target?.kind === 'gate' ? (gatesOfTeam(team).find((one) => one.key === target.key) ?? null) : null
  const title = agent !== null ? `${agent.name}, ${ROLE_LABEL[agent.role]}` : gateTitle(gate)
  return (
    <DetailPanel open={agent !== null || gate !== null} title={title} onClose={onClose}>
      {agent !== null && <AgentPanel agent={agent} team={team} />}
      {gate !== null && <GatePanel gate={gate} team={team} />}
    </DetailPanel>
  )
}
