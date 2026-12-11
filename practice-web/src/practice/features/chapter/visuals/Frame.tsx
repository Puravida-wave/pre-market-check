import type { ReactNode } from 'react'

/** A picture of the evidence. The sentence a screen reader hears is first; the drawing that only repeats it is hidden from it. */
export function Frame({ summary, className, children }: { summary: string; className?: string; children: ReactNode }) {
  return (
    <figure className={`visual ${className ?? ''}`.trim()}>
      <p className="sr-only">{summary}</p>
      {children}
    </figure>
  )
}

/** A small heading inside a picture. */
export function Panel({ title, aside, children, className }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`vpanel ${className ?? ''}`.trim()} aria-label={title}>
      <header className="vpanel-head"><h3>{title}</h3>{aside}</header>
      {children}
    </section>
  )
}
