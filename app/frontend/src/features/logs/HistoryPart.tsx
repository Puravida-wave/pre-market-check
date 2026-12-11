import { useState } from 'react'
import { Part } from '../../components/Part'
import { ReadingLine } from '../../components/ReadingLine'
import { next } from '../../lib/counting'
import { HistoryBody } from './HistoryBody'
import { useHistory } from './queries'

/** That the part's rows are read, and never written: the record is kept for good. */
const WHAT_IT_IS = 'The record kept for good, as it was written. It is read here and never changed.'

/**
 * The record kept for good (GET /history): whether it is intact in the server's own sentence, how many rows each table holds, and its latest rows,
 * newest first, 25 to a page. The server turns the pages, so a press of Next 25 reads the next one, stepping from the page the server last answered
 * so that two presses before an answer ask for one page. When the server does not answer, the part says why in the server's words, and the rest of
 * the screen stands.
 */
export function HistoryPart() {
  const [page, setPage] = useState(1)
  const history = useHistory(page)
  return (
    <Part title="History" note={WHAT_IT_IS}>
      <ReadingLine query={history} what="the history" />
      {history.data !== undefined && (
        <HistoryBody kept={history.data} onFirst={() => setPage(1)} onNext={() => setPage(next(history.data.page))} />
      )}
    </Part>
  )
}
