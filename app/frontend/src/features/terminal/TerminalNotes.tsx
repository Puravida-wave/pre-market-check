import type { UseQueryResult } from '@tanstack/react-query'
import { keyedTexts } from '../../lib/rowKeys'
import { notesOf } from './terminalWords'
import type { Terminal } from './types'

/**
 * What stands above the lines when something is missing: that what the Terminal may run is being read or could not be read, and once it is read, each
 * part of it the server could not read, and the runner's own sentence when a question to Claude cannot be asked now. Engine commands stay usable either way.
 */
export function TerminalNotes({ terminal }: { terminal: UseQueryResult<Terminal> }) {
  if (terminal.data === undefined) {
    const said = terminal.isError ? `What the Terminal may run could not be read: ${terminal.error.message}` : 'Reading what the Terminal may run.'
    return <p className="dx-tm-warn">{said}</p>
  }
  return <>{keyedTexts(notesOf(terminal.data)).map((note) => <p key={note.key} className="dx-tm-warn">{note.text}</p>)}</>
}
