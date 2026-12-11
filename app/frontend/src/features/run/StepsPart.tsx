import type { Pipeline } from '../../api/pipeline'
import { Part } from '../../components/Part'
import { WhoMark } from '../../components/WhoMark'
import { hrefOf } from '../../lib/hash'
import { phasesOf } from '../../lib/phases'
import { STATUS_WORD, WHO_WORD } from '../../lib/stepWords'

/**
 * The steps of workflow.json in their phases, as GET /pipeline gives them, as one table: the number, the name, who does it, where it stands and what
 * it found in one sentence. The name of a step opens its output. The page counts no step and adds none.
 */
export function StepsPart({ pipeline }: { pipeline: Pipeline }) {
  return (
    <Part title="The steps" note={pipeline.one_line}>
      <table className="dx-table dx-steps-table">
        <thead>
          <tr>
            <th scope="col">Step</th><th scope="col">Name</th><th scope="col">Who</th><th scope="col">Where it stands</th><th scope="col">What it found</th>
          </tr>
        </thead>
        {phasesOf(pipeline).map((phase) => (
          <tbody key={phase.key}>
            <tr className="dx-phase-row"><th scope="colgroup" colSpan={5}>{phase.name}</th></tr>
            {phase.steps.map((step) => (
              <tr key={step.key} data-status={step.status}>
                <td><WhoMark who={step.who} n={step.n} /></td>
                <th scope="row"><a className="dx-row-stretch" href={hrefOf('run', step.key)}>{step.name}</a></th>
                <td>{WHO_WORD[step.who]}</td>
                <td>{STATUS_WORD[step.status]}</td>
                <td>{step.summary}</td>
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </Part>
  )
}
