import type { ReactNode } from 'react'

/** The Documents · Logs panel beside the page: the files that were read or written, and the lines of the log. */
export function EvidencePanel({ children }: { children: ReactNode }) {
  return <section className="evidence" aria-label="Documents and logs">{children}</section>
}
