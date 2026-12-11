import type { ReactNode } from 'react'
import './drawer.css'

/** One thing a panel says: what it is and the server's words for it. */
export interface DetailField {
  label: string
  words: ReactNode
}

/** The fields of a thing, a label above its words, in the order given. A field the server did not record says so in its words: this adds none. */
export function DetailFields({ fields }: { fields: readonly DetailField[] }) {
  return (
    <dl className="dx-fields">
      {fields.map((field) => (
        <div key={field.label} className="dx-field">
          <dt>{field.label}</dt>
          <dd>{field.words}</dd>
        </div>
      ))}
    </dl>
  )
}
