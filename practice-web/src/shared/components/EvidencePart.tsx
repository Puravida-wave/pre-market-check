import type { ReactNode } from 'react'

/** One part of the Documents · Logs panel, under its small heading. */
export function EvidencePart({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="evidence-part">
      <h2 className="eyebrow">{title}</h2>
      {children}
    </div>
  )
}
