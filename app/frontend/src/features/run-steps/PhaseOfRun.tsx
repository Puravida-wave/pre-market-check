import type { PipelineStep } from '../../api/pipeline'
import type { Phase } from '../../lib/phases'
import type { StepExtras } from './stepExtras'
import { StepRow } from './StepRow'

/**
 * One phase of the run, as workflow.json names its block: its number above its name, then its steps in order. A phase workflow.json gives no number
 * has no number here: the page makes none up.
 */
export function PhaseOfRun({ phase, onPick, extras }: { phase: Phase; onPick: (step: PipelineStep) => void; extras: StepExtras }) {
  return (
    <section className="dx-rs-phase" aria-label={phase.name}>
      <header>
        {phase.number !== null && <p className="dx-rs-eyebrow">Phase {phase.number}</p>}
        <h3>{phase.name}</h3>
      </header>
      <ol>
        {phase.steps.map((step) => <StepRow key={step.key} step={step} onPick={onPick} extras={extras} />)}
      </ol>
    </section>
  )
}
