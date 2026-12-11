import { NotRecorded } from '../../components/NotRecorded'
import { keyedRows } from '../../lib/rowKeys'
import { CitedFields } from './CitedFields'
import { JsonTree } from './JsonTree'
import { citedWhere } from './rowWords'
import { citedRowsOf } from './sourceOf'

/**
 * What the row read, said as the rows it cites: each one's file and line, then its fields as a table. A row that recorded none says so, and what it
 * read that is not cited rows (no file named) is shown exactly as it arrived, in a dark block, never as a guess.
 */
export function ReadFacts({ read }: { read: unknown }) {
  const cited = citedRowsOf(read)
  return (
    <div className="dx-lg-readfacts">
      <p className="dx-lg-eyebrow">What it read</p>
      {read === null && <NotRecorded />}
      {read !== null && cited === null && <div className="dx-lg-read"><JsonTree value={read} /></div>}
      {cited !== null && keyedRows(cited, citedWhere).map(({ key, row }) => <CitedFields key={key} cited={row} />)}
    </div>
  )
}
