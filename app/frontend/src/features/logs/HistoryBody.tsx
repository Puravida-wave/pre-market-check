import { LooseProblems } from '../../components/LooseProblems'
import { PAGE_SIZE } from '../../components/Paged'
import { PageButtons } from '../../components/PageButtons'
import { HistoryCounts } from './HistoryCounts'
import { HistoryLatest } from './HistoryLatest'
import { HistorySaid } from './HistorySaid'
import type { History } from './types'

interface HistoryBodyProps {
  kept: History
  onFirst: () => void
  onNext: () => void
}

/**
 * What the server said of the record: its sentence (an alert when it found the record broken), what it could not read, the tables, and the latest rows
 * with the buttons that turn the pages, which stand right under the rows they turn, as the buttons of every table do: the page the rows are of is said
 * above them. A part the server could not read is null with its reason in `problems`: it is said as not read, never drawn as
 * a table with no row. A record that holds no row says so. Next 25 is offered only over a page that holds rows and only while the server says a later
 * page is there; First 25 is offered from every page after the first, even one that holds none, so that a person is never left on an empty page.
 */
export function HistoryBody({ kept, onFirst, onNext }: HistoryBodyProps) {
  const { latest } = kept
  const holdsRows = latest !== null && latest.length > 0
  /** The page number is said over a page of rows, and over an empty page after the first, which is the one a person can be left on. */
  const saysPage = holdsRows || (latest !== null && kept.page > 1)
  return (
    <>
      <HistorySaid intact={kept.intact} sentence={kept.sentence} />
      <LooseProblems problems={kept.problems} shown={[]} />
      {kept.tables === null
        ? <p className="dx-none">The tables could not be read, so their rows are not counted.</p>
        : <HistoryCounts tables={kept.tables} />}
      {latest === null && <p className="dx-none">The latest rows could not be read.</p>}
      {latest !== null && latest.length === 0 && (
        <p className="dx-none">{kept.page > 1 ? 'The history holds no row on this page.' : 'The history holds no row yet.'}</p>
      )}
      {saysPage && <p className="dx-meta">Page {kept.page} of {kept.pages}.</p>}
      {holdsRows && <HistoryLatest rows={latest} />}
      {latest !== null && (
        <PageButtons size={PAGE_SIZE} earlier={kept.page > 1} later={holdsRows && kept.page < kept.pages} onFirst={onFirst} onNext={onNext} />
      )}
    </>
  )
}
