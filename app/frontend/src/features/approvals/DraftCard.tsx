import { useState } from 'react'
import { NoteBox } from '../../components/NoteBox'
import type { DecideDraft } from '../../api/morning'
import { DraftDecide } from './DraftDecide'
import { DraftDecidedLine } from './DraftDecidedLine'
import { DraftGate } from './DraftGate'
import { DraftRead } from './DraftRead'
import { DraftTextBox } from './DraftTextBox'
import { DRAFT_STATE_WORDS } from './draftWords'

/**
 * One draft, in full: who it goes to, where it stands, why the approval gate is closed when it is, its exact text, and Approve, Edit and Reject with a
 * reason. A decision is made on the text that is on the card, under the person's own name. While a person edits, the text is a box, and Approve sends
 * their version beside the fingerprint of the original; Cancel puts the original back. An edit keeps the fingerprint of the text it began on: when the
 * agent changes the draft meanwhile, the card says so, and the decision stays on the old fingerprint, which the server refuses, never on the new text.
 */
const MOVED = 'The agent changed this draft while you edited it. Cancel, read the new text, and edit again.'

export function DraftCard({ draft, onApproved }: { draft: DecideDraft; onApproved: (owner: string) => void }) {
  const [editing, setEditing] = useState<{ text: string; from: string } | null>(null)
  const edit = editing === null ? null : editing.text
  const onEdit = (text: string | null) => setEditing((was) => (text === null ? null : { text, from: was === null ? draft.sha256 : was.from }))
  const moved = editing !== null && editing.from !== draft.sha256
  const waiting = draft.state === 'waiting' || draft.state === 'changed'
  return (
    <article className="dx-draft" aria-label={`Draft to ${draft.owner}`} data-state={draft.state}>
      <p className="dx-card-title">To {draft.owner} <span className="dx-pill" data-state={draft.state}>{DRAFT_STATE_WORDS[draft.state]}</span></p>
      <DraftDecidedLine draft={draft} />
      {waiting && <DraftGate reasons={draft.blocked} />}
      <DraftRead draft={draft} body={<DraftTextBox draft={draft} edit={edit} onEdit={onEdit} waiting={waiting} />} />
      {moved && <p role="alert">{MOVED}</p>}
      {waiting && <DraftDecide draft={draft} edit={edit} pin={editing === null ? draft.sha256 : editing.from} onApproved={onApproved} />}
      <NoteBox about={{ kind: 'draft', id: draft.name }} />
    </article>
  )
}
