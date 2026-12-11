import { useState, type ReactNode } from 'react'
import { keyedRows } from '../lib/rowKeys'
import { Paged } from './Paged'
import { RowDetail, type Opens } from './RowDetail'
import './table.css'

/** One column of a table: its heading, and what each row shows in it. */
export interface TableColumn<T> {
  head: string
  cell: (row: T) => ReactNode
  /** The column that names the row, read out as the row's heading. */
  names?: boolean
  /** The column that holds the button that opens the row, in a table whose rows open a panel: the one that names the row, or the first when none does. */
  opener?: true
  /** A figure, set to the right. */
  figure?: boolean
  /** A short word or date that keeps to one line, with the room it needs: a status ("Not run yet"), a date. A long text is not one. */
  oneLine?: true
  /** `false` for a cell that is itself a control: the panel of the row leaves it out, for a control in the panel would open something inside it. */
  panel?: false
}

interface DataTableProps<T> {
  rows: readonly T[]
  columns: TableColumn<T>[]
  /** What tells one row from another. Two rows with the same key are told apart by which time it comes. */
  keyOf: (row: T) => string
  /** For a table that grows at its end while it is read: it starts on the last page and stays there as rows are added. */
  following?: boolean
  /** When given, each row is a button that opens the row in the panel on the right, with the title and the extras this says. */
  opens?: Opens<T>
  /** The table's name, for a table that stands in a panel with no heading of its own. */
  label?: string
}

/** The classes of a column's cells and heading: a figure is set to the right, a one-line column keeps to one line. */
const classOf = (column: Pick<TableColumn<unknown>, 'figure' | 'oneLine'>): string | undefined => (
  [column.figure ? 'num' : null, column.oneLine ? 'dx-one-line' : null].filter((name) => name !== null).join(' ') || undefined
)

/**
 * Rows as a table, 25 at a time with Next 25, in the order the server gave them. Every cell is what the server sent, as it came. A table that says what its
 * rows open makes the name of each row a real button, stretched over the whole row: the keyboard reaches it, Enter opens the row in the panel on the right,
 * and closing the panel gives the keyboard back to the row. The panel follows the row while the server sends it again, and closes when the row is gone.
 */
export function DataTable<T>({ rows, columns, keyOf, following, opens, label }: DataTableProps<T>) {
  const [openKey, setOpenKey] = useState<string | null>(null)
  const keyed = keyedRows(rows, keyOf)
  const opener = columns.find((column) => column.opener) ?? columns.find((column) => column.names) ?? columns[0]
  const open = keyed.find(({ key }) => key === openKey)?.row ?? null
  return (
    <>
      <Paged rows={keyed} following={following}>
        {(page) => (
          <table className="dx-table" aria-label={label}>
            <thead>
              <tr>
                {columns.map((column) => <th key={column.head} scope="col" className={classOf(column)}>{column.head}</th>)}
              </tr>
            </thead>
            <tbody>
              {page.map(({ key, row }) => (
                <tr key={key}>
                  {columns.map((column) => {
                    const cell = opens !== undefined && column === opener
                      ? <button type="button" className="dx-row-open dx-row-stretch" onClick={() => setOpenKey(key)}>{column.cell(row)}</button>
                      : column.cell(row)
                    return column.names
                      ? <th key={column.head} scope="row">{cell}</th>
                      : <td key={column.head} className={classOf(column)}>{cell}</td>
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Paged>
      {opens !== undefined && <RowDetail row={open} columns={columns} opens={opens} onClose={() => setOpenKey(null)} />}
    </>
  )
}
