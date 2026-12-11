import { RunAllowed } from '../../components/RunAllowed'
import { ToolDialog } from './ToolDialog'

interface RecheckDialogProps {
  open: boolean
  onClose: () => void
  start: (by: string) => void
}

/**
 * Recheck: it starts the agents again, as Run the agents does, so it says what they do and what a run is allowed (the model, the turns, the minutes and
 * the cost, from the same field of the job card). It goes on in the background after the dialog closes, and Run shows it at work.
 */
export function RecheckDialog({ open, onClose, start }: RecheckDialogProps) {
  return (
    <ToolDialog open={open} title="Recheck" action="Recheck" onClose={onClose} start={start}>
      <p>
        The recheck starts the agents again, as Run the agents does. They use Claude, look into what the checks flagged and draft what the desk sends. They
        change no state and send nothing: a person decides. It goes on in the background, and the Run screen shows it at work.
      </p>
      <RunAllowed />
      <p className="dx-meta">The cost is Claude Code&apos;s estimate, not a bill.</p>
    </ToolDialog>
  )
}
