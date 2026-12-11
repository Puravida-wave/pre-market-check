import type { DecideDraft } from '../../api/morning'
import { DecisionMade } from './DecisionMade'

/** Who decided a draft, in the role they had saved, and when. Nothing is said of a draft nobody has decided. */
export function DraftDecidedLine({ draft }: { draft: DecideDraft }) {
  const decided = draft.decision
  if (decided === null) return null
  return (
    <p className="dx-meta">
      <DecisionMade
        verb={decided.decision === 'approved' ? 'Approved' : 'Rejected'}
        by={decided.by}
        role={decided.role}
        story={decided.story_at}
        at={decided.at}
        note={decided.note}
      />
    </p>
  )
}
