import type { UseQueryResult } from '@tanstack/react-query'
import { capital } from '@shared/lib/format'
import { PlaceholderLines } from './PlaceholderLines'
import './readingLine.css'

/** How many lines hold the place of a part that is being read. */
const LINES_HELD = 3

/**
 * The line that stands in a part's place while the part is read for the first time, or says why it could not be, in the server's own sentence; and
 * that stands over what was read when a later reading failed, with the words that what is shown is from the last reading. Nothing while what was read
 * is current. While the part is read for the first time, grey lines hold its place. `what` is the part as the words after "Reading": "the history".
 */
export function ReadingLine({ query, what }: { query: UseQueryResult<unknown>; what: string }) {
  if (query.isError) {
    const old = query.data === undefined ? '' : ' What you see is from the last reading.'
    return <p className="dx-unread dx-part-reading">{capital(what)} could not be read: {query.error.message}{old}</p>
  }
  if (query.data === undefined) {
    return (
      <>
        <p className="dx-meta dx-part-reading">Reading {what}.</p>
        <PlaceholderLines lines={LINES_HELD} />
      </>
    )
  }
  return null
}
