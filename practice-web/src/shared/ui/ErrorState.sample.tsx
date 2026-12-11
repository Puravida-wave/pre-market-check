import { ErrorState } from './ui'

/** Copy this: a part that did not load says so, says why, and offers to try again. */
export function ErrorStateSample() {
  return <ErrorState title="The desk did not load" message="The server did not answer." onRetry={() => undefined} />
}
