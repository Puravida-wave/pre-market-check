import type { LogRow } from '../../api/logs'
import { Paged } from '../../components/Paged'
import { Part } from '../../components/Part'
import { LogRowLine } from './LogRowLine'
import { datesWords } from './rowWords'

interface LogTableProps {
  rows: readonly LogRow[]
  selected: number | null
  /** The UTC dates the log's rows are of, each once: when there is more than one, each time says its date. */
  dates: readonly string[]
  onSelect: (n: number) => void
}

/** The rows the buttons and the search leave, 25 at a time, in the order the server gave them (newest first). Nothing here is sorted, joined or grouped. */
export function LogTable({ rows, selected, dates, onSelect }: LogTableProps) {
  const dated = dates.length > 1
  const spanning = datesWords(dates)
  return (
    <Part label="The log">
      {rows.length === 0
        ? <p className="dx-none">No row of the log answers to this.</p>
        : (
          <Paged rows={rows}>
            {(page) => (
              <table className="dx-lg-table" data-dated={dated || undefined}>
                <thead>
                  <tr>
                    <th scope="col">Time</th><th scope="col">Step</th><th scope="col">Who</th><th scope="col">What happened</th>
                    <th scope="col">Result</th><th scope="col">Reference</th>
                  </tr>
                </thead>
                <tbody>
                  {page.map((row) => <LogRowLine key={row.n} row={row} selected={row.n === selected} dated={dated} onSelect={onSelect} />)}
                </tbody>
              </table>
            )}
          </Paged>
        )}
      <p className="dx-note">Every row is kept unchanged with the day. Newest at the top.</p>
      {spanning !== null && <p className="dx-note">{spanning}</p>}
    </Part>
  )
}
