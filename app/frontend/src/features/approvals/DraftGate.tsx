import { Notice } from '@shared/ui/ui'
import { keyedTexts } from '../../lib/rowKeys'

/** Why the approval gate is closed, in the gate's own sentences. When it is open nothing is said. */
export function DraftGate({ reasons }: { reasons: readonly string[] }) {
  if (reasons.length === 0) return null
  return (
    <Notice tone="warn" icon="lock">
      <b>Approval is closed:</b>
      <ul className="plain-list">{keyedTexts(reasons).map((reason) => <li key={reason.key}>{reason.text}</li>)}</ul>
    </Notice>
  )
}
