import { Button } from '@shared/ui/ui'
import { doing, ONE_AT_A_TIME } from './toolWords'
import { useTools } from './useTools'

/** What the button asks for: to start the agents, or to stop the run this App started. */
export type AgentsAsk = 'agents' | 'stop'

/**
 * Run the agents, or Stop them while they work: the one button, wherever it stands. Pressing it says what is asked (`onAsk`); the dialog that takes the
 * name it runs under is `AgentsDialogs`, drawn by whoever owns the button, so that a button inside a panel can close the panel before the dialog opens.
 * One tool works at a time, and the button says so while another does.
 */
export function RunAgentsButton({ working, onAsk }: { working: boolean; onAsk: (ask: AgentsAsk) => void }) {
  const tools = useTools()
  const busy = tools.busy !== null
  return working
    ? (
      <Button variant="danger" busy={tools.busy === 'stop'} unavailable={busy} why={ONE_AT_A_TIME} onClick={() => onAsk('stop')}>
        {doing(tools.busy, 'stop', 'Stop')}
      </Button>
    )
    : (
      <Button busy={tools.busy === 'agents'} unavailable={busy} why={ONE_AT_A_TIME} onClick={() => onAsk('agents')}>
        {doing(tools.busy, 'agents', 'Run the agents')}
      </Button>
    )
}
