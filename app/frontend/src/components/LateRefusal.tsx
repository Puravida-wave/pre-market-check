import { Button, Notice } from '@shared/ui/ui'
import type { Decision, Pin } from '../lib/useDecision'

/**
 * What the server refused after the person closed the dialog, in the server's own sentence, where they are looking: on the card that owns the
 * decision, until they dismiss it. While the dialog is open the form says it in its place, so this says nothing then.
 */
export function LateRefusal<T extends Pin>({ decision }: { decision: Decision<T> }) {
  if (decision.target !== null || decision.refusal === null) return null
  return (
    <Notice tone="danger">
      <p>The server refused the decision: {decision.refusal}</p>
      <Button small onClick={decision.dismiss}>Dismiss</Button>
    </Notice>
  )
}
