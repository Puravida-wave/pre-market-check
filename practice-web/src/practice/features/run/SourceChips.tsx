import type { FileTarget } from '../files/FilesTab'
import { displayPath } from '../../../shared/lib/paths'

/** A file and a line, as a chip that opens Files at that line. */
function SourceChip({ file, line, onOpen }: { file: string; line: number; onOpen: (target: FileTarget) => void }) {
  const name = displayPath(file)
  return (
    <button type="button" className="src-chip" aria-label={`Open ${name} at line ${line}`} onClick={() => onOpen({ file, line })}>
      {name}, line {line}
    </button>
  )
}

/** "Source:" and then each file and line as a chip of its own, never run together. */
export function Sources({ list, onOpen }: { list: { file: string; line: number }[]; onOpen: (target: FileTarget) => void }) {
  if (!list.length) return null
  return (
    <p className="item-src">
      <span className="item-src-l">Source:</span>
      {list.map((s) => <SourceChip key={`${s.file}:${s.line}`} file={s.file} line={s.line} onOpen={onOpen} />)}
    </p>
  )
}
