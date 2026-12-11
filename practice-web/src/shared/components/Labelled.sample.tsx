import { Labelled } from './Term'

/** Copy this: a chip's label, with its meaning when the label is a word of the glossary. */
export function LabelledSample() {
  return <p><Labelled label="Discrepancy" /> <Labelled label="Anything else" /></p>
}
