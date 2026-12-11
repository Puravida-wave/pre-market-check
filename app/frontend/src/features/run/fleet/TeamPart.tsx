import type { ReactNode } from 'react'
import type { Agents, TeamAgent } from '../../../api/agents'
import { DataTable, type TableColumn } from '../../../components/DataTable'
import { Part } from '../../../components/Part'
import type { Opens } from '../../../components/RowDetail'
import { Said } from '../../../components/Said'
import { hrefOf } from '../../../lib/hash'
import { ROLE_LABEL } from '../../../lib/fleetWords'
import { unplaced } from '../../../lib/problems'
import { keyedTexts } from '../../../lib/rowKeys'
import { AgentLastCall } from './AgentLastCall'
import { countWords, handedWords, listedWords } from '../../../lib/agentWords'

/** The columns of the team, each cell as the server gave it: a state or a count that is null is not recorded, and the page works out none. */
const COLUMNS: TableColumn<TeamAgent>[] = [
  { head: 'Agent', names: true, cell: (agent) => <>{agent.name}{' '}<span className="dx-meta">{ROLE_LABEL[agent.role]}</span></> },
  { head: 'What it does', cell: (agent) => agent.does },
  { head: 'Model', cell: (agent) => <span className="dx-nobreak">{agent.model}</span> },
  { head: 'Tools', cell: (agent) => agent.tools },
  { head: 'Skills', cell: (agent) => listedWords(agent.skills) },
  { head: 'Where it stands', cell: (agent) => <span className="dx-nobreak"><Said words={agent.state} /></span> },
  { head: 'Handed', figure: true, cell: (agent) => <span className="dx-nobreak"><Said words={handedWords(agent)} /></span> },
  { head: 'Calls', figure: true, cell: (agent) => <span className="dx-nobreak"><Said words={countWords(agent.calls)} /></span> },
  { head: 'Refused', figure: true, cell: (agent) => <span className="dx-nobreak"><Said words={countWords(agent.refused)} /></span> },
  { head: 'Last thing it did', cell: (agent) => <AgentLastCall agent={agent} /> },
]

/** An agent in the panel on the right: its name and role, every column, and the way to its calls in the log of the day. */
const OPENS: Opens<TeamAgent> = {
  title: (agent) => `${agent.name}, ${ROLE_LABEL[agent.role]}`,
  more: () => <a className="dx-drawer-link" href={hrefOf('logs')}>Open the logs →</a>,
}

/** The parts of the answer the fleet diagram says in their own place when the server could not read them: the team's table does not say them again. */
export const IN_THE_DIAGRAM = ['hooks', 'judging']

/**
 * The team, the agents that do steps 7 to 12, as GET /agents gives it: one table with a row for each agent in the server's order: what it is, where it
 * stands, what it was handed, its calls and refusals, and the last thing it did. The page counts none of it. A blank has one of three words: "does not
 * apply" (nobody hands the lead or the judge work), "no call", or "not recorded". The server's own sentence of what it could not read comes first. What
 * the agents are doing now, which is `children`, stands under the table, in the same card.
 */
export function TeamPart({ team, children }: { team: Agents; children: ReactNode }) {
  const unread = unplaced(team.problems, IN_THE_DIAGRAM).map((problem) => problem.sentence)
  return (
    <Part title="The team">
      {keyedTexts(unread).map((problem) => <p key={problem.key} className="dx-unread">{problem.text}</p>)}
      {team.agents.length === 0 && <p className="dx-none">The server listed no agent.</p>}
      {team.agents.length > 0 && (
        <div className="dx-agents-table">
          <DataTable<TeamAgent> rows={team.agents} columns={COLUMNS} keyOf={(agent) => agent.name} opens={OPENS} label="The agents" />
        </div>
      )}
      {children}
    </Part>
  )
}
