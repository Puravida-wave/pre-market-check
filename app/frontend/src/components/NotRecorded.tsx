import './notRecorded.css'

/** What a part is called when the server did not record it. It is never 0 and never blank. */
export const NOT_RECORDED = 'not recorded'

/** A part the server did not record, said in words and set back from the words that were recorded: a blank or a 0 would look like a value. */
export function NotRecorded() {
  return <span className="dx-not-recorded">{NOT_RECORDED}</span>
}
