import { Spinner } from '@shared/components/Pills'
import type { PipelineStep } from '../../../api/pipeline'
import { Said } from '../../../components/Said'
import { WhoMark } from '../../../components/WhoMark'
import { hrefOf } from '../../../lib/hash'
import { STATUS_WORD } from '../../../lib/stepWords'

/**
 * One step of the run, as the pipeline gives it, in a stage of the fleet: its number in the mark of who does it, its name (a link to its output on Run),
 * where it stands in the desk's words, and what it found in the server's own. A step with nothing found says it is not recorded.
 */
export function StepLine({ step }: { step: PipelineStep }) {
  return (
    <li className="dx-fleet-step" data-status={step.status}>
      <WhoMark who={step.who} n={step.n} />
      <span className="dx-fleet-step-body">
        <a href={hrefOf('run', step.key)}>{step.name}</a>
        <span className="dx-fleet-status">{step.status === 'active' && <Spinner />}{STATUS_WORD[step.status]}</span>
        <span className="dx-fleet-found"><Said words={step.summary} /></span>
      </span>
    </li>
  )
}
