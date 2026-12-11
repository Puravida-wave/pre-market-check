import { DataTable } from '../../components/DataTable'
import { Part } from '../../components/Part'
import type { PipelineFile } from '../../api/pipeline'
import { asOfWords, fingerprintWords, rowsWords } from '../../lib/sourceWords'
import { useOpenFile } from '../file/FileViewer'

/**
 * The inputs as one table, 25 rows at a time. The name of each opens its rows, read only, exactly as they arrived. Where a source keeps its own
 * history, the run keeps the read and its fingerprint, never a copy. `day` is the day of the pipeline the files come from.
 */
export function SourcesTable({ day, files }: { day: string; files: readonly PipelineFile[] }) {
  const openFile = useOpenFile()
  return (
    <Part label="The inputs the run read" note="Where a source keeps its own history, the run keeps the read and its fingerprint, never a copy.">
      <DataTable<PipelineFile>
        rows={files}
        keyOf={(file) => file.file}
        columns={[
          {
            head: 'Input',
            names: true,
            cell: (file) => (
              <button
                type="button"
                className="dx-source dx-row-stretch"
                aria-label={`Open the rows of ${file.file}`}
                onClick={() => openFile({ day, file: file.file, line: null })}
              >
                {file.file}
              </button>
            ),
          },
          { head: 'How it is read', cell: (file) => file.read_as },
          { head: 'As of', cell: asOfWords },
          { head: 'Rows', figure: true, cell: rowsWords },
          { head: 'Fingerprint', cell: (file) => <span className="mono">{fingerprintWords(file)}</span> },
        ]}
      />
    </Part>
  )
}
