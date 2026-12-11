import { formatUtc } from '@shared/lib/format'
import { DataTable } from '../../components/DataTable'
import { partWords } from '../../lib/problems'
import type { HistoryRow } from './types'

/** The latest rows of the record, newest first as the server gave them, each with its number, when, which table and the server's line of what it records. */
export function HistoryLatest({ rows }: { rows: readonly HistoryRow[] }) {
  return (
    <DataTable<HistoryRow>
      rows={rows}
      keyOf={(one) => String(one.seq)}
      opens={{ title: (one) => `Row ${one.seq}` }}
      columns={[
        { head: 'Row', names: true, figure: true, cell: (one) => one.seq },
        { head: 'When', cell: (one) => formatUtc(one.at) },
        { head: 'Table', cell: (one) => partWords(one.table) },
        { head: 'What it records', cell: (one) => one.what },
      ]}
    />
  )
}
