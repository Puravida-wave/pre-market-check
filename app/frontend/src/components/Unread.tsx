import { keyedTexts } from '../lib/rowKeys'
import { partWords, reasonsFor, type Problem } from '../lib/problems'
import './unread.css'

/**
 * A part the server could not read, in the server's own sentence, in the place the part would have been. It is never shown as an empty list, and
 * never as "has not run".
 */
export function Unread({ part, problems }: { part: string; problems: readonly Problem[] }) {
  return (
    <div role="group" aria-label={`${partWords(part)} could not be read`}>
      {keyedTexts(reasonsFor(part, problems)).map(({ key, text }) => <p key={key} className="dx-unread dx-none"><b>Could not be read.</b> {text}</p>)}
    </div>
  )
}
