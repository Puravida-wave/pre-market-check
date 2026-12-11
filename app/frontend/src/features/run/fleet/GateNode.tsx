import { useId } from 'react'
import type { TeamAgent } from '../../../api/agents'
import { NOT_RECORDED } from '../../../components/NotRecorded'
import { Said } from '../../../components/Said'
import { WhoMark } from '../../../components/WhoMark'
import { hookWhen } from '../../../lib/fleetWords'
import { countWords } from '../../../lib/agentWords'
import type { Gate } from './fleet'
import { Fact } from './Fact'

interface GateNodeProps {
  gate: Gate
  /** The agents whose calls this gate sees: the guard's refusals of each, this run, as GET /agents gave them. */
  guarded: readonly TeamAgent[]
  onOpen: (gate: Gate) => void
}

/** What the guard refused of each agent it sees this run: its name and the count the server gave, or that it is not recorded. */
const refusedWords = (agents: readonly TeamAgent[]): string => agents.map((agent) => `${agent.name} ${countWords(agent.refused) ?? NOT_RECORDED}`).join(', ')

/**
 * One hook the settings wire, drawn as a gate in the flow: the file it runs and the event it runs on, one button over the whole gate, and when it runs.
 * A hook marked as code, since code decides what it lets through. The guard, which sees every call, says what it refused of each agent this run.
 */
export function GateNode({ gate, guarded, onOpen }: GateNodeProps) {
  const id = useId()
  const { hook } = gate
  return (
    <article className="dx-fleet-gate" data-event={hook.event} aria-labelledby={id}>
      <header>
        <WhoMark who="code" />
        <span className="dx-fleet-kind">Hook</span>
      </header>
      <h3 id={id}>
        <button type="button" className="dx-fleet-open dx-fleet-stretch" onClick={() => onOpen(gate)}>
          {hook.file ?? 'A hook'} <span className="dx-meta">on {hook.event}</span>
        </button>
      </h3>
      <p className="dx-fleet-when">{hookWhen(hook)}</p>
      {hook.event === 'PreToolUse' && (
        <dl className="dx-fleet-facts">
          <Fact label="Refused this run"><Said words={guarded.length === 0 ? null : refusedWords(guarded)} /></Fact>
        </dl>
      )}
    </article>
  )
}
