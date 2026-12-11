import { useOpenFile } from './FileViewer'

interface SourceButtonProps {
  day: string
  file: string
  line: number | null
  /** Runs just before the file opens, for whatever must close first because the file opens beside the page and nothing opens inside what opened. */
  before?: () => void
}

/** A file and a line, as a button that opens that row exactly as it arrived. A file with no line is only named. `day` is the day of the data that cites it. */
export function SourceButton({ day, file, line, before }: SourceButtonProps) {
  const openFile = useOpenFile()
  if (line === null) return <span className="dx-source dx-source-plain">{file}</span>
  return (
    <button type="button" className="dx-source" aria-label={`Open ${file} at line ${line}`} onClick={() => { before?.(); openFile({ day, file, line }) }}>
      {file} · line {line}
    </button>
  )
}
