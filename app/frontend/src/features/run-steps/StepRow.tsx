import { Spinner } from '@shared/components/Pills'
import type { PipelineStep } from '../../api/pipeline'
import { WhoMark } from '../../components/WhoMark'
import { STEP_WORD } from '../../lib/processWords'
import { WHO_WORD } from '../../lib/stepWords'
import { LIVE_STATUS, STANDS } from './standsWords'
import { AGENTS_OF_STEP, liveStepOf, type StepExtras } from './stepExtras'
import { StepAgents } from './StepAgents'

interface StepRowProps {
  step: PipelineStep
  onPick: (step: PipelineStep) => void
  extras: StepExtras
}

/**
 * One step of the run: its number in the mark of who does it, on the rail; its name (a click opens its output); who does it, in words; its plain
 * sentence; and where it stands with what the server found. While the checks run, a step of theirs stands as the running process says it (its state and
 * its line), and a step that is at work has the running mark. A step in which agents stand names them. Every word is the server's, and a time the server
 * does not record is not shown. The mark says who to a reader of the page as well, so the word beside the name is for the eye only.
 */
export function StepRow({ step, onPick, extras }: StepRowProps) {
  const live = liveStepOf(extras.live, step)
  const status = live === undefined ? step.status : LIVE_STATUS[live.state]
  const summary = live === undefined ? step.summary : live.summary
  const role = AGENTS_OF_STEP[step.key]
  return (
    <li className="dx-rs-step" data-status={status}>
      <div className="dx-rs-rail">
        <WhoMark who={step.who} n={step.n} />
        <span className="dx-rs-line" aria-hidden="true" />
      </div>
      <div className="dx-rs-body">
        <p className="dx-rs-head">
          <button type="button" className="dx-rs-name" onClick={() => onPick(step)}>{step.name}</button>
          <span className="dx-rs-who" data-who={step.who} aria-hidden="true">{WHO_WORD[step.who]}</span>
        </p>
        <p className="dx-rs-plain">{step.plain}</p>
        <p className="dx-rs-stands">
          {status === 'active' ? <Spinner /> : <span aria-hidden="true" className="dx-rs-dot" />}
          <b>{live === undefined ? STANDS[step.status] : STEP_WORD[live.state]}</b>
          {summary === null || summary === '' ? '' : ` · ${summary}`}
        </p>
        {role !== undefined && <StepAgents role={role} extras={extras} starts={step.key === 'chief'} />}
      </div>
    </li>
  )
}
