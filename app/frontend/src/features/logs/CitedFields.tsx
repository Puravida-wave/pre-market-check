import { DataTable, type TableColumn } from '../../components/DataTable'
import { NotRecorded } from '../../components/NotRecorded'
import { citedLabel, citedWhere } from './rowWords'
import type { CitedRow } from './sourceOf'

type Field = CitedRow['fields'][number]

const COLUMNS: TableColumn<Field>[] = [
  { head: 'Field', names: true, cell: ([name]) => name },
  { head: 'Value', cell: ([, value]) => value },
]

/** One row the line read: the file and the line it is, then its fields as a table of two columns, as the server recorded them. */
export function CitedFields({ cited }: { cited: CitedRow }) {
  return (
    <div className="dx-lg-cited">
      <p className="dx-lg-where">{citedWhere(cited)}</p>
      {cited.fields.length === 0
        ? <NotRecorded />
        : <DataTable rows={cited.fields} columns={COLUMNS} keyOf={([name]) => name} label={citedLabel(cited)} />}
    </div>
  )
}
