import { useEffect, useRef } from 'react'
import { CellValue } from './CellValue'
import { columnsOf } from './columns'
import type { CsvFile } from './dayFile'

/** The file as a table with line numbers, the cited line marked and scrolled into view: the whole file, or its first rows when the server
 * sent only those (`truncated`). */
export function CsvTable({ file, line }: { file: CsvFile; line: number | null }) {
  const box = useRef<HTMLDivElement>(null)
  const columns = columnsOf(file.header)
  const title = file.truncated === true ? `The first ${file.rows.length} rows of the file` : `The whole file · ${file.rows.length} rows`
  useEffect(() => {
    box.current?.querySelector('[data-hit]')?.scrollIntoView?.({ block: 'nearest' })
  }, [file, line])
  return (
    <section aria-label={file.truncated === true ? 'The first rows of the file' : 'The whole file'}>
      <h3 className="mini-h">{title}</h3>
      <div className="grid-box" ref={box} tabIndex={0} role="region" aria-label={`${file.path}, every row`}>
        <table className="grid">
          <thead>
            <tr>
              <th className="ln" scope="col">Line</th>
              {columns.map((column) => <th key={column.key} scope="col">{column.name}</th>)}
            </tr>
          </thead>
          <tbody>
            {file.rows.map((row) => (
              <tr key={row.line} data-hit={row.line === line || undefined} aria-current={row.line === line ? 'true' : undefined}>
                <th className="ln" scope="row">{row.line}</th>
                {columns.map((column) => <td key={column.key}><CellValue value={row.cells[column.at]} /></td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
