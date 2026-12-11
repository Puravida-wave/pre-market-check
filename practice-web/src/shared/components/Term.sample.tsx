import { Term } from './Term'
import { entryFor } from '../lib/glossary'

/** Copy this: one word with its meaning, shown on hover, on focus and on a press. Escape puts it away. */
export function TermSample() {
  const entry = entryFor('Missing evidence')
  return entry ? <Term entry={entry} /> : null
}
