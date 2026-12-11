import { useState } from 'react'
import { Button } from '@shared/ui/ui'
import type { ProcessDetail } from '../../api/processes'
import { ProcessSteps } from '../../components/ProcessSteps'

interface DoneLineProps {
  /** The server's sentence for the process that is done. */
  sentence: string
  /** The id of the run the tool made, when it made one. */
  run: string | undefined
  steps: NonNullable<ProcessDetail['steps']>
}

/**
 * A process that is done, in one line: the server's sentence, and the run id when the tool made a run. Its steps, with what each found, are behind one
 * plain button, named for what it does next (no menu or fold is on the page), so six steps do not push the rest of the screen down. A process that is
 * still running or that failed does not come here: its steps are in view.
 */
export function DoneLine({ sentence, run, steps }: DoneLineProps) {
  const [shown, setShown] = useState(false)
  return (
    <>
      <div className="dx-progress-line">
        <p>{sentence}{run !== undefined && <>{' '}<span className="dx-progress-run">Run {run}</span></>}</p>
        <Button small variant="ghost" onClick={() => setShown(!shown)}>{shown ? 'Hide the steps' : 'Show the steps'}</Button>
      </div>
      {shown && <ProcessSteps steps={steps} />}
    </>
  )
}
