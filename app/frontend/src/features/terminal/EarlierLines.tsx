import { keyedRows } from '../../lib/rowKeys'
import { EarlierLine } from './EarlierLine'
import type { TypedLine } from './types'

/** The lines typed in the Terminal before this session, oldest first, as the desk log keeps them. Each opens what the log says of it. */
export function EarlierLines({ history }: { history: TypedLine[] }) {
  if (history.length === 0) return <p className="dx-tm-info">No line has been typed in the Terminal yet.</p>
  return (
    <ol className="dx-tm-lines" aria-label="Lines typed earlier">
      {keyedRows(history, (one) => `${one.at} ${one.line}`).map(({ key, row }) => <EarlierLine key={key} typed={row} />)}
    </ol>
  )
}
