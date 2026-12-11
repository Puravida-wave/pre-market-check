import type { LogRow } from '../../api/logs'
import { CopyReference } from './CopyReference'
import { OpenInSource } from './OpenInSource'

/** The two buttons under the panel: open the row in its source (the main one, after `before`), and copy its reference. */
export function PanelActions({ row, day, before }: { row: LogRow; day: string | undefined; before?: () => void }) {
  return (
    <div className="dx-lg-actions">
      <OpenInSource row={row} day={day} before={before} />
      <CopyReference key={row.n} reference={row.reference} />
    </div>
  )
}
