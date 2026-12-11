import { useApprovals } from '../../../api/approvals'
import type { Board } from '../types'
import { hrefOf } from '../../../lib/hash'
import { MorningStep } from './MorningStep'

/**
 * The third step: what waits for a person, in the one sentence the To decide tab and screen are made from, and the way to decide it. When nothing waits
 * the sentence is followed by the server's own reason for the agents (`agent.reason`), never a bare "nothing".
 */
export function DecideStep({ agent, now }: { agent: Board['agent']; now: boolean }) {
  const { count, sentence } = useApprovals()
  const waits = count !== null && count > 0
  return (
    <MorningStep
      name="Decide"
      now={now}
      status={count === 0 ? `${sentence} ${agent.reason}` : sentence}
      action={waits ? <a href={hrefOf('to-decide')}>Open To decide</a> : undefined}
    />
  )
}
