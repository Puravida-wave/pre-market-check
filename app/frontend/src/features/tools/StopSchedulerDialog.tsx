import { ToolDialog } from './ToolDialog'
import { useTools } from './useTools'

/**
 * The dialog that stops the scheduler: it says that no job runs at its time after it, and asks the name it stops under. The Run screen's scheduler card
 * and the live log's Stop both open this one, so the words and the call are held here once.
 */
export function StopSchedulerDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const tools = useTools()
  return (
    <ToolDialog open={open} title="Stop the scheduler" action="Stop the scheduler" tone="danger" onClose={onClose} start={tools.stopScheduler}>
      <p>No job runs at its time after this. A job at work now finishes.</p>
    </ToolDialog>
  )
}
