import type { RunState, Workflow } from '../../../shared/api/types'
import { Dialog } from '../../../shared/ui/ui'
import { CanvasView } from './CanvasView'

interface Props {
  open: boolean
  run: RunState | null
  workflow: Workflow
  fileCount: number
  onClose: () => void
  /** A step was clicked. The timeline shows it. */
  onSelect: (n: number) => void
}

/** The run as a flow, full screen. */
export function CanvasOverlay({ open, run, workflow, fileCount, onClose, onSelect }: Props) {
  return (
    <Dialog open={open} onClose={onClose} title="The run as a canvas" full>
      <CanvasView run={run} workflow={workflow} fileCount={fileCount} selected={null} onSelect={onSelect} />
    </Dialog>
  )
}
