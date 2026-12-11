import { Button, Notice } from '@shared/ui/ui'
import type { UseQueryResult } from '@tanstack/react-query'
import { clockOf } from '../lib/clock'
import { useAfter } from '../lib/useAfter'
import './read.css'

/** A reading that is over before this is not told: the page reads again every few seconds, and a line that comes and goes each time is only noise. */
const WORTH_TELLING_MS = 600

/**
 * Says how fresh what is on screen is, in words: when the page read it ("Read at", never "As of", which is the time of the data); that it is being read
 * again, once that takes long enough to notice, on the same line, so that nothing moves; and that the last reading failed and what the server said. Only
 * the failed reading is announced. That the page lost the server is said once, in the bar, and not on every screen.
 */
export function ReadStatus<Data>({ query, what }: { query: UseQueryResult<Data>; what: string }) {
  const slow = useAfter(query.isFetching, WORTH_TELLING_MS)
  return (
    <div className="dx-read">
      <p className="dx-asof">
        Read at {clockOf(query.dataUpdatedAt)} UTC.
        {slow && <span className="dx-reading-again"> Reading {what} again. What you see is from the last reading.</span>}
      </p>
      {query.isRefetchError && (
        <div role="alert">
          <Notice tone="warn">
            {what} could not be read again: {query.error.message} What you see is from the last reading.{' '}
            <Button small onClick={() => void query.refetch()}>Try again</Button>
          </Notice>
        </div>
      )}
    </div>
  )
}
