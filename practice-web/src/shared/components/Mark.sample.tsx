import { Mark } from './Mark'

/** Copy this: a pass, a fail, and information only. Each is a shape and a word, and information is never a pass and never a fail. */
export function MarkSample() {
  return <p><Mark passed /> <Mark passed={false} /> <Mark passed={null} /></p>
}
