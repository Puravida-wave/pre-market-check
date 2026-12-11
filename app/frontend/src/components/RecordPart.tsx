import type { ReactNode } from 'react'
import type { Problem } from '../lib/problems'
import { DataTable, type TableColumn } from './DataTable'
import type { Opens } from './RowDetail'
import { Part } from './Part'
import { Unread } from './Unread'

interface RecordPartProps<Row> {
  title: string
  /** The name the server gives the part in `problems`, for when it could not read it. */
  part: string
  /** The rows, or null when the server could not read them: then the part says so in the server's sentence, never as an empty list. */
  rows: readonly Row[] | null
  /** What to say when there is no row. */
  none: string
  problems: readonly Problem[]
  columns: TableColumn<Row>[]
  keyOf: (row: Row) => string
  /** The one line under the title that says what the part holds. */
  note?: ReactNode
  /** What a click on a row opens in the panel on the right. A table whose rows open something of their own (the days) gives none. */
  opens?: Opens<Row>
}

/**
 * One headed part that holds one list of the server's as a table: unread in the server's own words, none in one plain line, or the rows, each of which
 * opens in the panel on the right.
 */
export function RecordPart<Row>({ title, part, rows, none, problems, columns, keyOf, note, opens }: RecordPartProps<Row>) {
  return (
    <Part title={title} note={note}>
      {rows === null && <Unread part={part} problems={problems} />}
      {rows !== null && rows.length === 0 && <p className="dx-none">{none}</p>}
      {rows !== null && rows.length > 0 && <DataTable rows={rows} columns={columns} keyOf={keyOf} opens={opens} />}
    </Part>
  )
}
