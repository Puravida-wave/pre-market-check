import { QueryScreen } from '../../components/QueryScreen'
import { EvalsBody } from './EvalsBody'
import './evals.css'
import { evalsSentence } from './evalsWords'
import { useEvals } from './queries'

/**
 * The three levels of the evals for the day, each as what a person's `score`, `path` or `judge` wrote: the score, the path check and the AI grader's
 * marks. Nothing is worked out here.
 */
export function EvalsScreen() {
  const evals = useEvals()
  return (
    <QueryScreen query={evals} what="The evals" title="Evals" answer={evalsSentence}>
      {(answered) => <EvalsBody evals={answered} />}
    </QueryScreen>
  )
}
