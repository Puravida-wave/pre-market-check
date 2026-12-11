import { Modal } from '../../components/Modal'
import { FileBody } from './FileBody'
import type { FileTarget } from './FileViewer'

const titleOf = (target: FileTarget | null): string => (target === null ? 'File' : target.line === null ? target.file : `${target.file}, line ${target.line}`)

/** A file and line of the day, opened in a drawer beside the page, read only. */
export function FileDialog({ target, onClose }: { target: FileTarget | null; onClose: () => void }) {
  return (
    <Modal open={target !== null} onClose={onClose} title={titleOf(target)} side>
      {target && <FileBody key={`${target.day}:${target.file}:${target.line}`} target={target} />}
    </Modal>
  )
}
