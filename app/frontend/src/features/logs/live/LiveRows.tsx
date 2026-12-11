import { Fragment } from 'react'
import type { Entry, LiveLine } from '../../../api/live'
import { LiveLineRow } from './LiveLineRow'
import { letGoWords } from './liveWords'
import { rowsOf } from './titledRows'

interface LiveRowsProps {
  entries: readonly Entry[]
  titleOf: (process: string) => string | null
  canOpen: (line: LiveLine) => boolean
  onOpen: (line: LiveLine) => void
}

/**
 * The entries of the log in the order they are held, each keyed by what it is: a line by the id the server gave it, with the date above it where it
 * changes.
 */
export function LiveRows({ entries, titleOf, canOpen, onOpen }: LiveRowsProps) {
  return rowsOf(entries, titleOf).map(({ entry, title, date }) => (
    entry.kind === 'line'
      ? (
        <Fragment key={entry.id}>
          {date !== null && <p className="dx-live-date">{date}</p>}
          <LiveLineRow line={entry.line} title={title} openable={canOpen(entry.line)} onOpen={onOpen} />
        </Fragment>
      )
      : <p key={entry.id} className="dx-live-note">{letGoWords(entry.count)}</p>
  ))
}
