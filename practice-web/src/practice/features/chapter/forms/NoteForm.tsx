import { useEffect, useState } from 'react'
import { Field } from '../../../../shared/components/FormParts'

const PREFIX = 'pm-note-'
const key = (id: string) => `${PREFIX}${id}`

function read(id: string): string {
  try {
    return localStorage.getItem(key(id)) ?? ''
  } catch {
    return ''
  }
}

/** Start again: the notes written in this browser are removed with everything else. */
export function forgetNotes(): void {
  try {
    Object.keys(localStorage).filter((k) => k.startsWith(PREFIX)).forEach((k) => localStorage.removeItem(k))
  } catch {
    // Nothing was kept.
  }
}

/** A note box. What is written is kept in this browser only: it is never sent anywhere. */
export function NoteForm({ id, question }: { id: string; question: string }) {
  const [text, setText] = useState(() => read(id))
  useEffect(() => setText(read(id)), [id])
  const change = (next: string) => {
    setText(next)
    try {
      localStorage.setItem(key(id), next)
    } catch {
      // the note then lasts until the page closes
    }
  }
  return (
    <div className="stack-s">
      <Field label={question}>{(fid) => <textarea id={fid} className="textarea" rows={3} value={text} onChange={(e) => change(e.target.value)} />}</Field>
      <p className="hint">Saved in this browser only.</p>
    </div>
  )
}
