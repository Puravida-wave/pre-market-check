import { Button } from '@shared/ui/ui'
import { useState, type ReactNode } from 'react'
import { ToolDialog } from '../tools/ToolDialog'
import { doing, ONE_AT_A_TIME } from '../tools/toolWords'
import { useTools } from '../tools/useTools'

interface StartToolProps {
  /** Which tool the button starts. */
  tool: 'score' | 'path'
  /** The words of the button, of its dialog's title and of the dialog's main button. */
  action: string
  /** What the tool does, in words. */
  children: ReactNode
}

/**
 * The main button of a part that starts a tool on the open day: it opens a dialog that says what the tool does and asks the name it runs under. Only one
 * tool works at a time, so while one does the button is off and says why. What the tool said is in the card, under the button, and the screen
 * reads again after it.
 */
export function StartTool({ tool, action, children }: StartToolProps) {
  const tools = useTools()
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button
        variant="primary"
        busy={tools.busy === tool}
        unavailable={tools.busy !== null}
        why={ONE_AT_A_TIME}
        onClick={() => setOpen(true)}
      >
        {doing(tools.busy, tool, action)}
      </Button>
      <ToolDialog open={open} title={action} action={action} onClose={() => setOpen(false)} start={tool === 'score' ? tools.score : tools.checkPath}>
        {children}
      </ToolDialog>
    </>
  )
}
