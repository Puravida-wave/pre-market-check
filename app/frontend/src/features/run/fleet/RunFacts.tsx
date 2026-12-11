import type { TeamAgent } from '../../../api/agents'
import { Said } from '../../../components/Said'
import { countWords, handedWords } from '../../../lib/agentWords'
import { Fact } from './Fact'

/** What this run did, as the guard's log gave it: a count that is null is not recorded, and a helper's hand-overs are counted. */
export function RunFacts({ agent }: { agent: TeamAgent }) {
  return (
    <>
      {agent.role === 'helper' && <Fact label="Handed"><Said words={handedWords(agent)} /></Fact>}
      <Fact label="Calls"><Said words={countWords(agent.calls)} /></Fact>
      <Fact label="Refused"><Said words={countWords(agent.refused)} /></Fact>
    </>
  )
}
