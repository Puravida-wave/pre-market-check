import { memo } from 'react'
import type { LiveLine } from '../../../api/live'
import { Said } from '../../../components/Said'
import { rowTime } from '../../../lib/logRows'
import { LineChip } from './LineChip'

interface LiveLineRowProps {
  line: LiveLine
  /** The title of its process, on the first line of the process after another. */
  title: string | null
  /** The line opens something: its words are a button. */
  openable: boolean
  onOpen: (line: LiveLine) => void
}

/**
 * One line of the log: the title of its process where the process changes, its time, a chip that says where it comes from, and its words in a monospace
 * face. A line that has something behind it (what the guard decided, what a person did, what a process printed) is a button that opens it. A line that
 * failed, is done or was blocked says so in a word, besides its colour.
 */
export const LiveLineRow = memo(function LiveLineRow({ line, title, openable, onOpen }: LiveLineRowProps) {
  return (
    <div className="dx-live-line" data-source={line.source} data-tone={line.tone}>
      {title !== null && <p className="dx-live-process">{title}</p>}
      <p className="dx-live-meta">
        <span className="dx-live-time"><Said words={rowTime(line.at)} /></span>
        <LineChip line={line} />
        {line.tone !== 'info' && line.source !== 'guard' && <span className="dx-live-tone" data-tone={line.tone}>{line.tone}</span>}
      </p>
      {openable
        ? <button type="button" className="dx-live-text dx-live-pick" onClick={() => onOpen(line)}>{line.text}</button>
        : <p className="dx-live-text">{line.text}</p>}
    </div>
  )
})
