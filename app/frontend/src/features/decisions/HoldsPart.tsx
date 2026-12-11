import { NOT_RECORDED } from '../../components/NotRecorded'
import { RecordPart } from '../../components/RecordPart'
import { Said } from '../../components/Said'
import { byColumn, decisionColumn, whenColumn } from './recordColumns'
import type { Feedback, FeedbackHold } from './types'

/** Every hold or trade on a market, newest first, with who and when. Nothing was sent: it is the desk's own record. */
export function HoldsPart({ feedback }: { feedback: Feedback }) {
  return (
    <RecordPart<FeedbackHold>
      title="Holds and trades"
      note="Nothing was sent. This is the desk's own record."
      part="hold_or_trade"
      rows={feedback.hold_or_trade}
      none="No hold or trade is on record."
      problems={feedback.problems}
      keyOf={(hold) => `${hold.market}:${hold.at}`}
      opens={{ title: (hold) => hold.market ?? NOT_RECORDED }}
      columns={[{ head: 'Market', names: true, cell: (hold) => <Said words={hold.market} /> }, decisionColumn, byColumn, whenColumn]}
    />
  )
}
