import type { Process } from '../api/processes'
import { STEP_WORD } from '../lib/processWords'
import './process.css'

/** The steps of a process (the checks' six), each with where it stands and the line the engine gave when it was done. The page counts none of them. */
export function ProcessSteps({ steps }: { steps: NonNullable<Process['steps']> }) {
  return (
    <ol className="dx-proc-steps">
      {steps.map((step) => (
        <li key={step.n} data-state={step.state}>
          <span className="dx-proc-n">{step.n}</span>
          <span className="dx-proc-step">
            <b>{step.name}</b> <span className="dx-proc-state" data-state={step.state}>{STEP_WORD[step.state]}</span>
            {step.summary !== null && <span className="dx-meta">{step.summary}</span>}
          </span>
        </li>
      ))}
    </ol>
  )
}
