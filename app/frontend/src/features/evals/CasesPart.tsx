import { RecordPart } from '../../components/RecordPart'
import { caseScoreWords, itemsWords, ranWords } from './evalsWords'
import type { Evals } from './queries'

type EvalCase = Evals['cases'][number]

/** Every day under inputs/, with what it is about, whether it ran and has an answer key, its items and its score, line by line. */
export function CasesPart({ evals }: { evals: Evals }) {
  return (
    <RecordPart<EvalCase>
      title="Cases"
      part="cases"
      rows={evals.cases}
      none="No day is under inputs/."
      problems={evals.problems}
      keyOf={(evalCase) => evalCase.day}
      opens={{ title: (evalCase) => evalCase.day }}
      columns={[
        { head: 'Day', names: true, cell: (evalCase) => evalCase.day },
        { head: 'About', cell: (evalCase) => evalCase.about ?? 'A day of the desk' },
        { head: 'Ran', cell: ranWords },
        { head: 'Answer key', cell: (evalCase) => (evalCase.has_answer_key ? 'Yes' : 'No') },
        { head: 'Items', cell: itemsWords },
        { head: 'Score', cell: caseScoreWords },
      ]}
    />
  )
}
