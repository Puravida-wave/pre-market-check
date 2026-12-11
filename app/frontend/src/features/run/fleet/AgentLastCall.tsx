import { NotRecorded } from '../../../components/NotRecorded'
import { RefusedMark } from '../../../components/RefusedMark'
import { Said } from '../../../components/Said'
import { rowTime } from '../../../lib/logRows'
import { noCallWords } from '../../../lib/agentWords'
import type { TeamAgent } from '../../../api/agents'

/**
 * The last thing an agent did with its time: its time, then the call in the workshop app's own words, as the server gave them. A call the guard refused
 * says so first, in words. An agent with no call says "no call" when the guard's log was read, and says it is not recorded when it could not be.
 */
export function AgentLastCall({ agent }: { agent: TeamAgent }) {
  const { last } = agent
  if (last === null) {
    const none = noCallWords(agent)
    return none === null ? <NotRecorded /> : <>{none}</>
  }
  return (
    <>
      {last.blocked && <><RefusedMark />{' '}</>}
      <Said words={rowTime(last.at)} />{' '}{last.text}
    </>
  )
}
