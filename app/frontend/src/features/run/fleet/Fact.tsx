import type { ReactNode } from 'react'

/** One thing a node says of itself, as one row of its list of definitions: what it is, and the server's words for it. */
export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}
