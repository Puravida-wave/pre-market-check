import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import type { Agents } from '../../../api/agents'
import type { Pipeline } from '../../../api/pipeline'
import { Part } from '../../../components/Part'
import { Unread } from '../../../components/Unread'
import { agentOf, agentPathOf, AGENTS_PART } from '../../../lib/hash'
import { FleetDiagram } from './FleetDiagram'
import { FleetPanel, type Target } from './FleetPanel'

const HINT = 'Press an agent or a hook to see all of it.'

/** What the panel shows: a hook that was pressed, or else the agent the address names (`#/run/agents/<name>`), or nothing. */
function targetOf(gate: string | null, agent: string | undefined): Target | null {
  if (gate !== null) return { kind: 'gate', key: gate }
  return agent === undefined ? null : { kind: 'agent', name: agent }
}

/**
 * The fleet of agents as a diagram, at the top of Run, under the server's own sentence of the day's run: the stages of a run in order, with the agents
 * and the hooks that stand in them. A part the server could not read (the hooks, the judge's votes) is said in its place in the server's sentence.
 * Pressing an agent or a hook opens it in the panel on the right. An agent is named by the address (`#/run/agents/<name>`), as Run names a step, so that a
 * link from the Run steps arrives on its node and the Back button closes it; a hook is held by the part itself.
 */
export function FleetPart({ team, pipeline }: { team: Agents; pipeline: Pipeline }) {
  const { sub, part } = useParams()
  const navigate = useNavigate()
  const [gate, setGate] = useState<string | null>(null)
  const named = sub === AGENTS_PART ? part : undefined
  // The panel also closes itself when the address moves (Back, a link): then the address already says where the person went, and it is left alone.
  const close = () => {
    setGate(null)
    if (agentOf(window.location.hash) !== null) void navigate('/run')
  }
  const judgeUnread = team.agents.some((agent) => agent.role === 'judge' && agent.judging === null)
  return (
    <Part title="The fleet" note={team.sentence}>
      <p className="dx-meta">{HINT}</p>
      {team.hooks === null && <Unread part="hooks" problems={team.problems} />}
      {judgeUnread && <Unread part="judging" problems={team.problems} />}
      <FleetDiagram
        team={team}
        pipeline={pipeline}
        onAgent={(agent) => {
          setGate(null)
          void navigate(agentPathOf(agent.name))
        }}
        onGate={(opened) => setGate(opened.key)}
      />
      <FleetPanel team={team} target={targetOf(gate, named)} onClose={close} />
    </Part>
  )
}
