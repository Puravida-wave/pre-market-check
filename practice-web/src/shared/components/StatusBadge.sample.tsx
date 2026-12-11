import { StatusBadge } from './Pills'

/** Copy this: where a step of the run stands, as a word with a shape. */
export function StatusBadgeSample() {
  return <p><StatusBadge status="done" /> <StatusBadge status="waiting" /> <StatusBadge status="failed" /></p>
}
