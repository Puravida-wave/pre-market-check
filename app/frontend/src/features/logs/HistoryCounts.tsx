import { DataTable } from '../../components/DataTable'
import { partWords } from '../../lib/problems'
import type { HistoryTable } from './types'

/** How many rows each table of the record holds, in the schema's order as the server gave it. A table with no row holds 0: it was read, and it is empty. */
export function HistoryCounts({ tables }: { tables: readonly HistoryTable[] }) {
  return (
    <DataTable<HistoryTable>
      rows={tables}
      keyOf={(one) => one.table}
      opens={{ title: (one) => partWords(one.table) }}
      columns={[
        { head: 'Table', names: true, cell: (one) => partWords(one.table) },
        { head: 'Rows', figure: true, cell: (one) => one.rows },
      ]}
    />
  )
}
