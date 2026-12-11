import type { Agents, TeamAgent } from '../../../api/agents'
import { DetailFields, type DetailField } from '../../../components/DetailFields'
import { NotRecorded } from '../../../components/NotRecorded'
import { Said } from '../../../components/Said'
import { countWords, handedWords, listedWords } from '../../../lib/agentWords'
import { lastRunWords, ROLE_MEANS, votesWords } from '../../../lib/fleetWords'
import { hrefOf } from '../../../lib/hash'
import { AgentLastCall } from './AgentLastCall'
import { ChecksList } from './ChecksList'
import { QuestionsList } from './QuestionsList'

/**
 * An agent in the panel on the right: every field of its row as the server gave it, with what the page knows of its kind in the owner's words, where it
 * stands, its last call, and the way to its calls in Logs (the judge's to the Evals too).
 */
export function AgentPanel({ agent, team }: { agent: TeamAgent; team: Agents }) {
  const fields: DetailField[] = [
    { label: 'What it is', words: ROLE_MEANS[agent.role] },
    { label: 'What it does', words: agent.does },
    { label: 'Model', words: <span className="dx-nobreak">{agent.model}</span> },
    { label: 'Tools', words: agent.tools },
    { label: agent.role === 'helper' ? 'Finding skills' : 'Skills', words: listedWords(agent.skills) },
    ...(agent.role === 'helper'
      ? [{ label: 'Stream', words: <Said words={agent.stream} /> }, { label: 'Checks', words: <ChecksList agent={agent} /> }]
      : []),
    ...(agent.role === 'judge'
      ? [
        { label: 'Votes a draft', words: agent.judging === null ? <NotRecorded /> : votesWords(agent.judging) },
        { label: 'Rubric questions', words: <QuestionsList agent={agent} /> },
      ]
      : []),
    ...(agent.role === 'helper' ? [{ label: 'Handed', words: <Said words={handedWords(agent)} /> }] : []),
    { label: 'Where it stands', words: <Said words={agent.state} /> },
    { label: 'Calls', words: <Said words={countWords(agent.calls)} /> },
    { label: 'Refused by the guard', words: <Said words={countWords(agent.refused)} /> },
    { label: 'Last thing it did', words: <AgentLastCall agent={agent} /> },
    ...(agent.role === 'lead' ? [{ label: 'The last run was', words: <Said words={lastRunWords(team.run)} /> }] : []),
  ]
  return (
    <>
      <DetailFields fields={fields} />
      <a className="dx-drawer-link" href={hrefOf('logs')}>Open its calls in the logs →</a>
      {agent.role === 'judge' && <a className="dx-drawer-link" href={hrefOf('evals')}>Open the Evals screen →</a>}
    </>
  )
}
