import { Glossed } from './Term'

/** Copy this: a sentence in which each word of the glossary is marked once. Words between backticks are shown as code. */
export function GlossedSample() {
  return <p><Glossed text="A discrepancy is never erased. Run `./pm run practice` to see one." /></p>
}
