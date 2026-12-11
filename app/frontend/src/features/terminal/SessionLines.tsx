import { SessionEntry } from './SessionEntry'
import type { Entry } from './useSession'

/** The lines run in this panel, oldest first, and last the line that is running now. Nothing when none has been typed. */
export function SessionLines({ entries, running }: { entries: Entry[]; running: string | null }) {
  if (entries.length === 0 && running === null) return null
  return (
    <ol className="dx-tm-lines" aria-label="Lines run in this panel">
      {entries.map((entry) => <SessionEntry key={entry.key} entry={entry} />)}
      {running !== null && (
        <li className="dx-tm-block">
          <p className="dx-tm-typed"><span aria-hidden="true">$ </span>{running}</p>
          <p className="dx-tm-info" role="status">Running the line.</p>
        </li>
      )}
    </ol>
  )
}
