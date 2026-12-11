import { StatePill } from './Pills'

/** Copy this: a state of the engine as a word with a shape, with how many items are in it. */
export function StatePillSample() {
  return <p><StatePill state="discrepancy" count={2} /> <StatePill state="completed" /></p>
}
