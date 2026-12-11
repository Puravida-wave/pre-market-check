import type { Agents } from '../../../api/agents'
import { useControls } from '../../../api/controls'
import { DetailFields, type DetailField } from '../../../components/DetailFields'
import { ReadingLine } from '../../../components/ReadingLine'
import { Said } from '../../../components/Said'
import { Unread } from '../../../components/Unread'
import { hookHolds, hookWhen } from '../../../lib/fleetWords'
import { hrefOf } from '../../../lib/hash'
import { partWords } from '../../../lib/problems'
import { AgentCounts } from './AgentCounts'
import type { Gate } from './fleet'
import { WallSaid } from './WallSaid'

/**
 * A hook in the panel on the right: when it runs, what it holds, and the walls of the harness it stands for, each as GET /controls says it holds now
 * (the guard's calls and refusals of each agent this run too). A hook no wall names says so: the page lists no wall that the server does not.
 */
export function GatePanel({ gate, team }: { gate: Gate; team: Agents }) {
  const controls = useControls()
  const { hook } = gate
  const walls = controls.data === undefined ? null : controls.data.harness
  const fields: DetailField[] = [
    { label: 'When it runs', words: hookWhen(hook) },
    { label: 'What it holds', words: <Said words={hookHolds(hook)} /> },
    { label: 'Event', words: hook.matcher === null ? hook.event : `${hook.event}, on ${hook.matcher}` },
    { label: 'Time limit', words: hook.timeout === null ? 'none set' : `${hook.timeout} seconds` },
    ...(walls === null ? [] : hook.walls.map((part) => ({ label: partWords(part), words: <WallSaid wall={walls.find((one) => one.part === part)} /> }))),
    ...(hook.event === 'PreToolUse'
      ? team.agents.filter((agent) => agent.role !== 'judge').map((agent) => ({ label: `${agent.name}, this run`, words: <AgentCounts agent={agent} /> }))
      : []),
  ]
  return (
    <>
      <ReadingLine query={controls} what="the walls of the harness" />
      <DetailFields fields={fields} />
      {controls.data !== undefined && walls === null && <Unread part="harness" problems={controls.data.problems} />}
      {walls !== null && hook.walls.length === 0 && <p className="dx-meta">The harness lists no wall for this hook.</p>}
      <a className="dx-drawer-link" href={hrefOf('settings')}>Open the harness in Settings →</a>
    </>
  )
}
