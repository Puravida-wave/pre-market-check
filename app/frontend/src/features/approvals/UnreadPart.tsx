import { Notice } from '@shared/ui/ui'
import { unread } from '../../api/approvals'
import type { Morning } from '../../api/morning'
import { sentencesFor } from '../../lib/problems'

/**
 * What waits by the server's list but whose text could not be read. It says so, in the server's own sentence, and names what waits: it is never left
 * out as if nothing waited.
 */
export function UnreadPart({ answer }: { answer: Morning }) {
  const names = unread(answer)
  if (names.length === 0) return null
  const [why] = sentencesFor('decide', answer.problems)
  return (
    <Notice tone="warn" icon="alert">
      <b>What a decision needs could not be read.</b> {why ?? 'The server listed what waits, and sent no text for it.'}
      {' '}Still waiting, by the server&apos;s list: {names.join(', ')}.
    </Notice>
  )
}
