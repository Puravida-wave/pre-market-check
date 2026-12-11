import { CasesPart } from './CasesPart'
import { GraderPart } from './GraderPart'
import { NumberCheckPart } from './NumberCheckPart'
import { PathPart } from './PathPart'
import type { Evals } from './queries'
import { ScorePart } from './ScorePart'

/**
 * This day's score against answers written first, line by line, then the run's checks (the path check and the number check), the AI grader's marks
 * as advice, and every case under inputs/.
 */
export function EvalsBody({ evals }: { evals: Evals }) {
  return (
    <>
      <ScorePart evals={evals} />
      <PathPart evals={evals} />
      <NumberCheckPart check={evals.number_check} />
      <GraderPart evals={evals} />
      <CasesPart evals={evals} />
    </>
  )
}
