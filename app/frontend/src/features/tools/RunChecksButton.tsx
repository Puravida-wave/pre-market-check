import { Button } from '@shared/ui/ui'
import { useId, useState } from 'react'
import { useMeta } from '../../api/meta'
import { ToolDialog } from './ToolDialog'
import { doing, ONE_AT_A_TIME } from './toolWords'
import { useTools } from './useTools'

/** Where the checks run, in words: on the sandbox's copy or on the repo. Nothing is said until the desk has said which it is. */
const SANDBOX_WORDS = ' They run on the sandbox copy.'
const REAL_WORDS = ' They run on the repo, as ./pm run does.'

/** The time of day to judge the day at: only the sandbox takes one, and a box left empty means the day's own clock. */
const atOf = (sandbox: boolean, at: string): string | null => (sandbox && at !== '' ? at : null)

/**
 * Run the checks, as the one main button wherever it stands: it opens a dialog that says what runs and where, asks the name it runs under, and in
 * sandbox mode takes a time of day to judge the day at (`at` of POST /checks). Left empty, the day is judged at its own clock.
 */
export function RunChecksButton() {
  const mode = useMeta().data?.mode
  const tools = useTools()
  const [open, setOpen] = useState(false)
  const [at, setAt] = useState('')
  const id = useId()
  const sandbox = mode === 'sandbox'
  const close = () => {
    setOpen(false)
    setAt('')
  }
  return (
    <>
      <Button variant="primary" busy={tools.busy === 'checks'} unavailable={tools.busy !== null} why={ONE_AT_A_TIME} onClick={() => setOpen(true)}>
        {doing(tools.busy, 'checks', 'Run the checks')}
      </Button>
      <ToolDialog open={open} title="Run the checks" action="Run the checks" onClose={close} start={(by) => tools.runChecks(by, atOf(sandbox, at))}>
        <p>The code&apos;s checks run: no AI and no cost.{mode !== undefined && (sandbox ? SANDBOX_WORDS : REAL_WORDS)}</p>
        {sandbox && (
          <div className="field">
            <label htmlFor={id}>Judge the day at (optional)</label>
            <input
              id={id}
              type="time"
              className="input"
              value={at}
              onChange={(event) => setAt(event.target.value)}
              aria-describedby={`${id}-hint`}
            />
            <p id={`${id}-hint`} className="hint">Left empty, the day is judged at its own clock.</p>
          </div>
        )}
      </ToolDialog>
    </>
  )
}
