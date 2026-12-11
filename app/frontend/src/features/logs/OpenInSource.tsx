import { Button } from '@shared/ui/ui'
import type { LogRow } from '../../api/logs'
import { readOf } from '../../lib/logRows'
import { useOpenFile } from '../file/FileViewer'
import { sourceOf } from './sourceOf'

/**
 * The one main button of the panel: it opens the row in the file it was read from, as it arrived. A row that names no file says why it cannot. `before`
 * runs just before the file opens, for a panel that must close first: nothing opens inside what opened.
 */
export function OpenInSource({ row, day, before }: { row: LogRow; day: string | undefined; before?: () => void }) {
  const openFile = useOpenFile()
  const source = sourceOf(readOf(row))
  const why = source === null ? 'This row does not name the file and line it was read from.' : 'The day of this log has not been read yet.'
  return (
    <Button
      className="dx-lg-main"
      unavailable={source === null || day === undefined}
      why={why}
      onClick={() => {
        if (source === null || day === undefined) return
        before?.()
        openFile({ day, file: source.file, line: source.line })
      }}
    >
      Open the row in its source
    </Button>
  )
}
