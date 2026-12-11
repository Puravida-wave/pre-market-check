import { DraftText } from '@shared/components/DraftText'
import { APPROVE_DRAFTS } from '@shared/lib/permissions'
import { Button } from '@shared/ui/ui'
import type { DecideDraft } from '../../api/morning'
import { useMay } from '../../components/useMay'
import { DraftEditor } from './DraftEditor'

interface DraftTextBoxProps {
  draft: DecideDraft
  /** The text in the box while a person edits, or null while they do not. */
  edit: string | null
  onEdit: (text: string | null) => void
  /** Whether the draft waits for a person: only then may it be edited. */
  waiting: boolean
}

/**
 * The text of a draft and the one way to change it, as a part of the card of its own: the exact text, or the box a person edits it in, and Edit, or
 * Cancel while they edit. Edit is for a role that may approve drafts: what a person types is only ever sent with their approval.
 */
export function DraftTextBox({ draft, edit, onEdit, waiting }: DraftTextBoxProps) {
  const may = useMay(APPROVE_DRAFTS, 'approve or reject a draft')
  return (
    <article className="dx-draft-text" aria-label={`The text of the draft to ${draft.owner}`}>
      {edit === null
        ? <DraftText text={draft.text} label={`The exact text of the draft to ${draft.owner}`} />
        : <DraftEditor draft={draft} text={edit} onChange={onEdit} />}
      {waiting && (
        <Button small unavailable={!may.allowed} why={may.why} onClick={() => onEdit(edit === null ? draft.text : null)}>
          {edit === null ? 'Edit' : 'Cancel'}
        </Button>
      )}
    </article>
  )
}
