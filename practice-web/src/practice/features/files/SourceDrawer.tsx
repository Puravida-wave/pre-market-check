import { api } from '../../../shared/api'
import { Button, Dialog, Empty, ErrorState, Skeleton } from '../../../shared/ui/ui'
import { useAsync } from '../../../shared/hooks/useAsync'
import { FileView } from './FileView'
import { findFile, type FileTarget } from './FilesTab'
import { PRACTICE_FILE } from './practice'

interface Props {
  scenario: string
  /** The file and line a citation points to. Null while the drawer is closed. */
  target: FileTarget | null
  onClose: () => void
  /** The Files window, where the practice borrow data can be changed. */
  onOpenInFiles: (target: FileTarget) => void
}

/** The file of a citation in a drawer beside the page, opened at its line with that row marked and every column named. Read only: cells are changed in Files. */
function Source({ scenario, target, onOpenInFiles }: { scenario: string; target: FileTarget; onOpenInFiles: (target: FileTarget) => void }) {
  const files = useAsync(() => api.listFiles(scenario), [scenario])
  const path = files.data ? findFile(files.data.files, target.file) : null
  if (files.status === 'error') return <ErrorState message={files.error ?? ''} onRetry={files.reload} />
  if (!files.data) return <Skeleton lines={8} />
  if (!path) return <Empty icon="file" title="This file is not among the day's files">{target.file} is not an input file of this morning. Open Files to see which ones there are.</Empty>
  return (
    <>
      {path === PRACTICE_FILE && <p className="tab-note"><span>To change a cell of the borrow data, open it in Files. Here it is read only.</span><Button small onClick={() => onOpenInFiles({ file: path, line: target.line })}>Open in Files</Button></p>}
      <FileView scenario={scenario} path={path} line={target.line} />
    </>
  )
}

/** A citation chip opens this: the cited file, at the cited line. */
export function SourceDrawer({ scenario, target, onClose, onOpenInFiles }: Props) {
  return (
    <Dialog open={target !== null} onClose={onClose} title={target ? `${target.file}${target.line === null ? '' : `, line ${target.line}`}` : 'Source'} side>
      {target && <Source key={`${target.file}:${target.line}`} scenario={scenario} target={target} onOpenInFiles={onOpenInFiles} />}
    </Dialog>
  )
}
