import { QueryScreen } from '../../components/QueryScreen'
import { DecisionsBody } from './DecisionsBody'
import { decisionsSentence } from './decisionsSentence'
import { useFeedback } from './queries'

/**
 * What the desk said: every decision on a draft, every confirmation, every hold or trade and every note, newest first, then what the decisions became
 * and the memory a person approved. The files of feedback/ are not listed.
 */
export function DecisionsScreen() {
  const feedback = useFeedback()
  return (
    <QueryScreen query={feedback} what="The desk's feedback" title="Record" answer={decisionsSentence}>
      {(answer) => <DecisionsBody feedback={answer} />}
    </QueryScreen>
  )
}
