import { approvalsWaiting } from '../../api/approvals'
import { useMorning } from '../../api/morning'
import { QueryScreen } from '../../components/QueryScreen'
import { NoRun } from '../tools/NoRun'
import { ApprovalsBody } from './ApprovalsBody'
import './approvals.css'

/**
 * Every draft and explanation that waits for a person, in full, each with Approve and Reject with a reason. Nothing is sent. The first sentence is the
 * one the tab's count and Today's Needs you are made from, so the three always agree. A day with nothing to decide says why, in the server's words.
 */
export function ApprovalsScreen() {
  const morning = useMorning()
  return (
    <QueryScreen query={morning} what="What waits for you" title="To decide" answer={(answer) => approvalsWaiting(answer).sentence}>
      {(answer) => (answer.morning.has_run ? <ApprovalsBody answer={answer} /> : <NoRun />)}
    </QueryScreen>
  )
}
