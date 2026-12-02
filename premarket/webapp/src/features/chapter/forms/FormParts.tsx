import { useId, type ReactNode } from 'react'
import { Notice } from '../../../components/ui'

/** A labelled field. The label is a real label, so the field has a name for a screen reader. */
export function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children(id)}
    </div>
  )
}

/** Your name is typed, never filled in for you. */
export function NameField({ value, onChange, invalid }: { value: string; onChange: (v: string) => void; invalid: boolean }) {
  return (
    <Field label="Your name">
      {(id) => <input id={id} className="input" autoComplete="off" value={value} placeholder="First and last name" aria-invalid={invalid} onChange={(e) => onChange(e.target.value)} />}
    </Field>
  )
}

/** What a form says after it ran: one sentence that it worked, or the one that says why not. */
export function FormNote({ saved, error }: { saved: string | null; error: string | null }) {
  return (
    <div role="status">
      {saved && <Notice tone="ok">{saved}</Notice>}
      {error && <Notice tone="danger">{error}</Notice>}
    </div>
  )
}
