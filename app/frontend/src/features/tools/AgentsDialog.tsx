import { useControls } from '../../api/controls'
import { ReadingLine } from '../../components/ReadingLine'
import { Unread } from '../../components/Unread'
import { ToolDialog } from './ToolDialog'
import { RunLimitLine } from '../../components/RunLimitLine'

interface AgentsDialogProps {
  open: boolean
  onClose: () => void
  start: (by: string) => void
}

/**
 * Run the agents: what they do, and what a run is allowed (the model, the turns, the minutes and the cost), as the job card holds it in GET /controls.
 * The run goes on in the background after the dialog closes; Run shows the step at work, and Logs holds the run.
 */
export function AgentsDialog({ open, onClose, start }: AgentsDialogProps) {
  const controls = useControls()
  const got = controls.data
  return (
    <ToolDialog open={open} title="Run the agents" action="Start under your name" onClose={onClose} start={start}>
      <p>The agents look into what the checks flagged and draft what the desk sends. They change no state and send nothing: a person decides.</p>
      <ReadingLine query={controls} what="what a run is allowed" />
      {got !== undefined && (got.run_limits === null
        ? <Unread part="run_limits" problems={got.problems} />
        : <RunLimitLine limits={got.run_limits} budget={got.spend === null ? null : got.spend.budget_per_run_usd} />)}
      <p className="dx-meta">The cost is Claude Code&apos;s estimate, not a bill.</p>
    </ToolDialog>
  )
}
