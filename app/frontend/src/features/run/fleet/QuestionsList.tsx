import type { TeamAgent } from '../../../api/agents'
import { NotRecorded } from '../../../components/NotRecorded'

/** The questions of the rubric each of the judge's votes answers, yes or no, in the rubric's order; not recorded when the server could not read them. */
export function QuestionsList({ agent }: { agent: TeamAgent }) {
  if (agent.judging === null) return <NotRecorded />
  return <ol className="dx-fleet-list">{agent.judging.questions.map((one) => <li key={one.id}>{one.question}</li>)}</ol>
}
