import type { ReactNode } from 'react'
import './columns.css'

interface ColumnsProps {
  /** What the right column holds, in words, for a screen reader. */
  label: string
  /** The cards of the right column. */
  right: ReactNode
  /** The cards of the middle column. */
  children: ReactNode
}

/**
 * The two columns of a screen: the middle, and a right column beside it that a screen reader names. The middle comes first in the order of reading. It is
 * one column under the other when the page is narrow. Settings stands on it.
 */
export function Columns({ label, right, children }: ColumnsProps) {
  return (
    <div className="dx-columns">
      <div className="dx-middle">{children}</div>
      <aside className="dx-right" aria-label={label}>{right}</aside>
    </div>
  )
}
