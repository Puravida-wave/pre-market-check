import { StepCheck } from '@shared/components/StepCheck'
import type { PipelineStep } from '../api/pipeline'
import { STATUS_WORD } from '../lib/stepWords'
import { Modal } from './Modal'
import { WhoMark } from './WhoMark'
import './stepOutput.css'

/** What workflow.json says a step needs before it runs for real, or that it says nothing. */
const NOT_WRITTEN = 'Not written in workflow.json.'

/**
 * The output of one step, in a dialog: who does it and where it stands, what it found, its own words, the check made on it, and what it needs before
 * it runs for real, each as the server gave it. Run opens it from the address (`#/run/<key>`); the Run steps panel opens it after the panel has
 * closed, never inside it. Closing it is the caller's to say.
 */
export function StepOutputDialog({ step, onClose }: { step: PipelineStep | null; onClose: () => void }) {
  return (
    <Modal open={step !== null} onClose={onClose} title={step === null ? 'Step' : `Step ${step.n}: ${step.name}`}>
      {step && (
        <div className="dx-step-output">
          <p><WhoMark who={step.who} /> <b>{STATUS_WORD[step.status]}</b></p>
          <p>{step.summary}</p>
          <p className="dx-meta">{step.plain}</p>
          <StepCheck validation={step.validation} />
          <dl className="dx-row">
            <dt>Before it runs for real</dt><dd>{step.production ?? NOT_WRITTEN}</dd>
            <dt>Without it</dt><dd>{step.dies_without ?? NOT_WRITTEN}</dd>
          </dl>
        </div>
      )}
    </Modal>
  )
}
