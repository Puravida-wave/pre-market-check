import { NOT_RECORDED } from '../../components/NotRecorded'
import { RecordPart } from '../../components/RecordPart'
import { Said } from '../../components/Said'
import { EditedVersions } from './EditedVersions'
import { byColumn, whenColumn, wordsColumn } from './recordColumns'
import { decisionWithEdit } from './decisionWithEdit'
import type { Feedback, FeedbackDraft } from './types'

/** What a decision that covers its draft's text is out of date with, in the server's lists, if anything. */
function coverage(draft: FeedbackDraft): string {
  const behind = draft.out_of_date
  if (behind === undefined) return 'Yes'
  const parts = [...behind.settings.map((setting) => `setting ${setting}`), ...behind.items.map((item) => `item ${item}`)]
  return parts.length === 0 ? 'Yes' : `Yes, out of date with ${parts.join(', ')}`
}

/**
 * Whether a decision still covers the draft's text, by the server's word for how it stands: it does, the text changed after it, or the draft is gone.
 * Every word is answered, so a word the server adds fails the type-check here instead of reading as a yes.
 */
function standing(draft: FeedbackDraft): string {
  switch (draft.standing) {
    case 'current': return coverage(draft)
    case 'changed': return 'No: the text changed after it'
    case 'gone': return 'No: the draft is gone'
  }
}

/** Every decision on a draft, newest first: the draft, the decision, who and when, their exact words, and whether it still covers the text. */
export function DraftsPart({ feedback }: { feedback: Feedback }) {
  return (
    <RecordPart<FeedbackDraft>
      title="Decisions on drafts"
      part="drafts"
      rows={feedback.drafts}
      none="No decision on a draft is on record."
      problems={feedback.problems}
      keyOf={(draft) => `${draft.draft}:${draft.at}`}
      opens={{ title: (draft) => draft.draft ?? NOT_RECORDED, more: (draft) => <EditedVersions draft={draft} /> }}
      columns={[
        { head: 'Draft', names: true, cell: (draft) => <Said words={draft.draft} /> },
        decisionWithEdit,
        byColumn,
        whenColumn,
        wordsColumn,
        { head: 'Still covers the text', cell: standing },
      ]}
    />
  )
}
