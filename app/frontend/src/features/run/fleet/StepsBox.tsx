import { useId } from 'react'
import type { PipelineStep, StepWho } from '../../../api/pipeline'
import { WhoMark } from '../../../components/WhoMark'
import { StepList } from './StepList'

interface StepsBoxProps {
  title: string
  /** What the stage is, as the mark says it. A stage whose steps carry the server's own marks (the recheck's) has none of its own. */
  who?: StepWho
  /** The steps of the stage, as the pipeline listed them: none when it was not read or does not list them. */
  steps: readonly PipelineStep[]
  /** A line of the page's own that says what the stage is, in the owner's words. */
  note?: string
}

/** A stage of the fleet that no agent of the team runs: what code does, what a person decides, what a recheck starts. Its steps are the pipeline's. */
export function StepsBox({ title, who, steps, note }: StepsBoxProps) {
  const id = useId()
  return (
    <article className="dx-fleet-box" data-who={who} aria-labelledby={id}>
      <header>
        {who !== undefined && <WhoMark who={who} />}
        <h3 id={id}>{title}</h3>
      </header>
      {note !== undefined && <p className="dx-fleet-note">{note}</p>}
      <StepList steps={steps} />
    </article>
  )
}
