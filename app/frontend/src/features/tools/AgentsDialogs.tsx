import { AgentsDialog } from './AgentsDialog'
import type { AgentsAsk } from './RunAgentsButton'
import { ToolDialog } from './ToolDialog'
import { useTools } from './useTools'

/** The dialogs of Run the agents and of Stop: each asks the name the tool runs under, through the page's tools. Only the one that was asked is open. */
export function AgentsDialogs({ asked, onClose }: { asked: AgentsAsk | null; onClose: () => void }) {
  const tools = useTools()
  return (
    <>
      <AgentsDialog open={asked === 'agents'} onClose={onClose} start={tools.runAgents} />
      <ToolDialog open={asked === 'stop'} title="Stop the agents" action="Stop the agents" tone="danger" onClose={onClose} start={tools.stopAgents}>
        <p>The run of the agents this App started stops, as Ctrl+C stops ./pm agent. What it wrote so far stays, and the record says it was stopped.</p>
      </ToolDialog>
    </>
  )
}
