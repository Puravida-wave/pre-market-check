import type { Cite } from '../../happened/types'
import type { FileTarget } from '../files/FilesTab'

/** A source of a card, in words. A file and a line is a button that opens the file in a drawer at that line. */
export function CiteChip({ cite, onOpenFile }: { cite: Cite; onOpenFile: (target: FileTarget) => void }) {
  const { open } = cite
  if (!open) return <span className="cite">{cite.text}</span>
  return (
    <button type="button" className="cite" aria-label={`Open ${open.file} at line ${open.line}`} onClick={() => onOpenFile({ file: open.file, line: open.line })}>
      {cite.text}
    </button>
  )
}
