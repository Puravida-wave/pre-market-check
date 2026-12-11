import type { LogRow } from '../../api/logs'
import { RowFacts } from './RowFacts'

/**
 * The panel on the right: the row that was selected, with who did it, what the guard said and what it read, each as the server recorded it. A part the
 * server did not record says so. With no row selected it says what a click does.
 */
export function RowPanel({ row, day, dated }: { row: LogRow | null; day: string | undefined; dated: boolean }) {
  return (
    <aside className="dx-lg-card dx-lg-panel" aria-label="The selected row">
      <p className="dx-lg-eyebrow">Selected row</p>
      {row === null
        ? <p className="dx-none">Choose a row of the log to see who did it, what the guard said and what it read.</p>
        : (
          <>
            <h2 className="dx-lg-title">{row.text}</h2>
            <RowFacts row={row} day={day} dated={dated} />
          </>
        )}
    </aside>
  )
}
