import { useId, type ReactNode } from 'react'
import './part.css'

type Naming = { title: string; label?: never } | { label: string; title?: never }

/**
 * One part of a screen, drawn as a card: a column holds at most six. A part with a `title` is headed by it (an `h2`); a part that holds one table and
 * nothing else is named by a `label` and has no heading of its own. `note` is the one line that says what it holds.
 */
export function Part({ title, label, note, children }: Naming & { note?: ReactNode; children: ReactNode }) {
  const id = useId()
  return (
    <section className="dx-part" aria-labelledby={title === undefined ? undefined : id} aria-label={label}>
      {title !== undefined && <h2 id={id}>{title}</h2>}
      {note && <p className="dx-note">{note}</p>}
      {children}
    </section>
  )
}
