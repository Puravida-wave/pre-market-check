import { useId, type ReactNode } from 'react'

/**
 * A part inside a card, under its own heading: the card holds it, so the column still counts one card. Run holds at most six; the team and what the
 * agents are doing now are one card, because both are the agents, one table of who they are and one of what they do.
 */
export function Subpart({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  const id = useId()
  return (
    <section className="dx-fleet-sub" aria-labelledby={id}>
      <h3 id={id}>{title}</h3>
      {note && <p className="dx-note">{note}</p>}
      {children}
    </section>
  )
}
