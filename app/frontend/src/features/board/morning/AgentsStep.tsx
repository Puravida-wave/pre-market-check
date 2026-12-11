import { hhmm } from '@shared/lib/clock'
import { AgentsAction } from './AgentsAction'
import type { AgentsStatus } from './agentsStatus'
import { AgentsProgress } from './AgentsProgress'
import { AgentsRefusal } from './AgentsRefusal'
import { MorningStep } from './MorningStep'

/** Where the agents stand, in words: the server's own for a stage that is off or could not run. */
function agentsWords(status: AgentsStatus): string {
  switch (status.kind) {
    case 'running': return 'Working.'
    case 'start': return 'Not started.'
    case 'done': return status.at === null ? 'Done.' : `Done at ${hhmm(status.at)}.`
    case 'said': return status.words
  }
}

/**
 * The second step: the agents. Not started, with Run the agents; working, with the step they are at, the seconds and a bar, and Stop where the server
 * says it can be stopped; done, and when; or off or failed, in the server's words. A refusal is said beside the button.
 */
export function AgentsStep({ status, read, now }: { status: AgentsStatus; read: number; now: boolean }) {
  return (
    <MorningStep name="Agents" now={now} status={agentsWords(status)} action={<AgentsAction status={status} />}>
      {status.kind === 'running' && <AgentsProgress running={status.running} read={read} />}
      <AgentsRefusal />
    </MorningStep>
  )
}
