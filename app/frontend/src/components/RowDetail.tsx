import type { ReactNode } from 'react'
import { DetailFields, type DetailField } from './DetailFields'
import { DetailPanel } from './DetailPanel'
import type { TableColumn } from './DataTable'

/** What a click on a row of a table opens in the panel on the right. */
export interface Opens<T> {
  /** The row's name, the title of the panel. */
  title: (row: T) => string
  /** Fields the server gives for the row that no column shows, after the columns. */
  also?: (row: T) => DetailField[]
  /** Where to read more about the row: a link, a line, after its fields. A link that leaves for another screen closes the panel. */
  more?: (row: T) => ReactNode
}

interface RowDetailProps<T> {
  /** The row that is open, or null. */
  row: T | null
  columns: readonly TableColumn<T>[]
  opens: Opens<T>
  onClose: () => void
}

/** What the row says in the panel: the columns that are not its name or a control, then the fields the table adds. */
function fieldsOf<T>(row: T, columns: readonly TableColumn<T>[], opens: Opens<T>): DetailField[] {
  const shown = columns.filter((column) => !column.names && column.panel !== false)
  const added = opens.also === undefined ? [] : opens.also(row)
  return [...shown.map((column) => ({ label: column.head, words: column.cell(row) })), ...added]
}

/**
 * One row in the panel on the right: every column of the table but the one that names the row, each with its heading, as the table shows it, and then
 * what the table adds. A column that is itself a control is left out (`panel: false`): a control in the panel would open something inside it.
 */
export function RowDetail<T>({ row, columns, opens, onClose }: RowDetailProps<T>) {
  const fields = row === null ? [] : fieldsOf(row, columns, opens)
  return (
    <DetailPanel open={row !== null} title={row === null ? '' : opens.title(row)} onClose={onClose}>
      {row !== null && (
        <>
          {fields.length > 0 && <DetailFields fields={fields} />}
          {opens.more?.(row)}
        </>
      )}
    </DetailPanel>
  )
}
