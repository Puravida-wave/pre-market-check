import type { TeamAgent } from '../../../api/agents'
import { NotRecorded } from '../../../components/NotRecorded'
import { votesWords } from '../../../lib/fleetWords'
import { Fact } from './Fact'

/**
 * What the judge does with a draft, on its node: the votes. Not recorded when the server could not read them. The questions each vote answers are the
 * rubric's, and they are in the judge's panel: with them on the node, Run would show more than the 300 words of sentences a screen may.
 */
export function JudgeFacts({ agent }: { agent: TeamAgent }) {
  return <Fact label="Votes">{agent.judging === null ? <NotRecorded /> : votesWords(agent.judging)}</Fact>
}
