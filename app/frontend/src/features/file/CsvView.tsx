import { CsvRow } from './CsvRow'
import { CsvTable } from './CsvTable'
import type { CsvFile } from './dayFile'

/** Why the cited line is not shown as a row: it is the header, it is not a row of the file, or, when the server sent only the file's start,
 * it is not among the rows sent. */
const NOT_A_ROW = (line: number, cut: boolean) => (line === 1
  ? 'Line 1 is the header: the names of the columns.'
  : cut ? `Line ${line} is not among the rows shown here.` : `Line ${line} is not a row of this file.`)

/** A table file: the cited row on its own with its column names, and then the file with that line marked. */
export function CsvView({ file, line }: { file: CsvFile; line: number | null }) {
  const hit = file.rows.find((row) => row.line === line)
  return (
    <>
      {hit && <CsvRow header={file.header} row={hit} />}
      {!hit && line !== null && <p className="hint">{NOT_A_ROW(line, file.truncated === true)}</p>}
      <CsvTable file={file} line={line} />
    </>
  )
}
