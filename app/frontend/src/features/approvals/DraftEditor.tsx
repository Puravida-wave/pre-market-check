import { useId } from 'react'
import type { DecideDraft } from '../../api/morning'

/** The draft's text as a box a person edits, starting from the text as it was read. Nothing is sent until they approve it. */
export function DraftEditor({ draft, text, onChange }: { draft: DecideDraft; text: string; onChange: (text: string | null) => void }) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>Your version of the draft to {draft.owner}</label>
      <textarea id={id} className="textarea dx-draft-edit" rows={12} value={text} onChange={(event) => onChange(event.target.value)} />
    </div>
  )
}
