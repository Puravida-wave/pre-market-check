import type { PipelineStep } from '../../../api/pipeline'
import { NotRecorded } from '../../../components/NotRecorded'
import { StepLine } from './StepLine'

/** The steps of a stage of the fleet as the pipeline gave them, in its order; with none, that they are not recorded. */
export function StepList({ steps }: { steps: readonly PipelineStep[] }) {
  if (steps.length === 0) return <p><NotRecorded /></p>
  return <ol className="dx-fleet-steps">{steps.map((step) => <StepLine key={step.key} step={step} />)}</ol>
}
