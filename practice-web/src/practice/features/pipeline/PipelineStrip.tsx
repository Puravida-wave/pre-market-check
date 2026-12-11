import type { StepStatus } from '../../../shared/api/types'
import { Icon } from '../../../shared/ui/Icon'
import { Spinner } from '../../../shared/components/Pills'
import { type PipelineModel, type PipelineStep } from './model'

/** Words under a step's name for the states that need a look: done and not started are told by their mark alone. */
const STATE_WORD: Partial<Record<StepStatus, string>> = { active: 'Running', waiting: 'Waiting', failed: 'Failed', out_of_date: 'Out of date' }

function Mark({ step }: { step: PipelineStep }) {
  switch (step.status) {
    case 'done': return <Icon name="check" size={13} strokeWidth={3} />
    case 'active': return <Spinner />
    case 'waiting': return <Icon name="hourglass" size={12} strokeWidth={2.4} />
    case 'failed': return <Icon name="x" size={13} strokeWidth={3} />
    case 'out_of_date': return <Icon name="refresh" size={12} strokeWidth={2.4} />
    default: return <i className="pipe-idle" />
  }
}

function Step({ step }: { step: PipelineStep }) {
  return (
    <li>
      <a href={step.href} className="pipe-step" data-status={step.status} data-who={step.who} data-built={step.built || undefined} aria-label={step.label} title={step.label}>
        <span className="pipe-dot" aria-hidden="true"><Mark step={step} /></span>
        <span className="pipe-name" aria-hidden="true">{step.name}</span>
        <span className="pipe-state" aria-hidden="true">{STATE_WORD[step.status]}</span>
      </a>
    </li>
  )
}

/**
 * The run's pipeline in one row, at the top of every chapter: the steps in order, Code then Claude then a person, each with where it stands
 * now; the guard as a band under the agent's steps; scoring after the run. The steps this chapter builds are lit and the rest are quiet.
 * A step opens the system view at that step.
 */
export function PipelineStrip({ model }: { model: PipelineModel }) {
  return (
    <nav className="pipe" aria-label="The pipeline">
      <header className="pipe-head">
        <h3 className="eyebrow">The pipeline</h3>
        <p className="pipe-legend"><i aria-hidden="true" />Built in this chapter</p>
      </header>
      <p className="sr-only">{model.summary}</p>
      <div className="pipe-scroll">
        <ol className="pipe-groups">
          {model.groups.map((g) => (
            <li key={g.id} className="pipe-group" data-group={g.id}>
              <span className="pipe-title">{g.title}</span>
              <ol className="pipe-steps">{g.steps.map((s) => <Step key={s.key} step={s} />)}</ol>
              {g.id === 'agent' && (
                <a href={model.guard.href} className="pipe-guard" data-built={model.guard.built || undefined} aria-label={model.guard.label} title={model.guard.label}>
                  <Icon name="shield" size={13} aria-hidden="true" /><span aria-hidden="true">The guard · {model.guard.detail}</span>
                </a>
              )}
            </li>
          ))}
          <li className="pipe-group" data-group="scoring">
            <span className="pipe-title">After</span>
            <ol className="pipe-steps"><Step step={model.scoring} /></ol>
          </li>
        </ol>
      </div>
    </nav>
  )
}
