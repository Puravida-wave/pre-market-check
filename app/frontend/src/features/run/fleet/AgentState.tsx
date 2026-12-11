import { Spinner } from '@shared/components/Pills'
import type { TeamAgent } from '../../../api/agents'
import { Said } from '../../../components/Said'

/**
 * Where an agent stands, in the server's word, with the running mark beside it while it works. The mark is the shared spinner, which holds still for a
 * person who asked for less motion; the word says it too, so the mark is never the whole of it.
 */
export function AgentState({ agent }: { agent: TeamAgent }) {
  return (
    <p className="dx-fleet-state" data-state={agent.state ?? 'unknown'}>
      {agent.state === 'working' ? <Spinner /> : <span className="dx-fleet-dot" aria-hidden="true" />}
      <span className="sr-only">Where it stands: </span>
      <Said words={agent.state} />
    </p>
  )
}
