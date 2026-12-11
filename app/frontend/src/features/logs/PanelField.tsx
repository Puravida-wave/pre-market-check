import type { ReactNode } from 'react'

/** One line of the panel's box: its label and the server's words, or the words "not recorded" when the server has none. */
export function PanelField({ label, words }: { label: string; words: ReactNode }) {
  return (
    <div className="dx-lg-field">
      <dt>{label}</dt>
      <dd>{words}</dd>
    </div>
  )
}
