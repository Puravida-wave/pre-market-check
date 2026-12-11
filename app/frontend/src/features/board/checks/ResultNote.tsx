import { WhoMark } from '../../../components/WhoMark'
import type { BoardBlocker } from '../types'
import '../../../components/words.css'

/**
 * What the agents said about an item, apart from what code said, in the AI's mark. Their words appear only while the number check stands behind them,
 * and the chip in code's mark says so; otherwise the note says why there are none.
 */
export function ResultNote({ blocker }: { blocker: BoardBlocker }) {
  if (blocker.note_checked && blocker.agent_note !== null) {
    return (
      <div className="dx-ai-note">
        <p><WhoMark who="agent" /> {blocker.agent_note}</p>
        <p className="dx-chips"><span className="dx-check-chip" data-who="code">Code · number check stands behind it</span></p>
      </div>
    )
  }
  if (blocker.note_held !== null) return <p className="dx-ai-note"><WhoMark who="agent" /> {blocker.note_held}</p>
  if (blocker.looked_into) return <p className="dx-none">The agents wrote about this. Their note has not passed the number check, so it is not shown.</p>
  return <p className="dx-none">Not looked into yet.</p>
}
