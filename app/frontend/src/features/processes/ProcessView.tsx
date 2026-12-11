import { Button } from '@shared/ui/ui'
import type { UseQueryResult } from '@tanstack/react-query'
import { type ProcessDetail } from '../../api/processes'
import { DetailFields } from '../../components/DetailFields'
import { ProcessState } from '../../components/ProcessState'
import { ProcessSteps } from '../../components/ProcessSteps'
import { ReadingLine } from '../../components/ReadingLine'
import { ProcessOutput } from './ProcessOutput'
import { byWords, endedWords, secondsWords, startedWords } from '../../lib/processWords'
import './processes.css'

/** What the list says of a process, as the fields of one. */
const fieldsOf = (one: ProcessDetail) => [
  { label: 'Who', words: byWords(one.by) },
  { label: 'Started', words: startedWords(one).replace(/^started /, '') },
  { label: 'Ended', words: endedWords(one) },
  { label: 'Seconds', words: secondsWords(one.seconds) },
  { label: 'Day', words: one.day ?? 'no day' },
]

/**
 * One process in the panel: the server's sentence and its state, who started it, when, the seconds, its steps with what each found, and everything it
 * printed. The way back to the list is the first thing, and has the keyboard.
 */
export function ProcessView({ detail, onBack }: { detail: UseQueryResult<ProcessDetail>; onBack: () => void }) {
  const one = detail.data
  return (
    <>
      <Button small autoFocus onClick={onBack}>Back to the processes</Button>
      <ReadingLine query={detail} what="this process" />
      {one !== undefined && (
        <>
          <p className="dx-proc-top"><ProcessState state={one.state} /><span>{one.sentence}</span></p>
          <DetailFields fields={fieldsOf(one)} />
          {one.steps !== null && (
            <>
              <h3 className="dx-subhead">Steps</h3>
              <ProcessSteps steps={one.steps} />
            </>
          )}
          <h3 className="dx-subhead">What it printed</h3>
          <ProcessOutput output={one.output} truncated={one.truncated} />
        </>
      )}
    </>
  )
}
