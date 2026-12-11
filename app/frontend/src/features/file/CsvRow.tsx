import { CellValue } from './CellValue'
import { columnsOf } from './columns'
import type { CsvFile } from './dayFile'

/** The cited row on its own, each value under its column name, exactly as it arrived. */
export function CsvRow({ header, row }: { header: readonly string[]; row: CsvFile['rows'][number] }) {
  return (
    <section aria-label={`Line ${row.line} as it arrived`}>
      <h3 className="mini-h">Line {row.line}, as it arrived</h3>
      <dl className="dx-row">
        {columnsOf(header).map((column) => (
          <div key={column.key}>
            <dt>{column.name}</dt>
            <dd><CellValue value={row.cells[column.at]} /></dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
