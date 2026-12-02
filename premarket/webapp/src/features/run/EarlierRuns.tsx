import type { HistoryRun } from '../../api/types'

const SHOWN = 5

/** The earlier runs of a day, newest first. */
export function EarlierRuns({ history }: { history: HistoryRun[] }) {
  return (
    <div className="sheet stack-s">
      <h3 className="mini-h">Earlier runs of this day</h3>
      <ul className="plain-list">
        {history.slice(0, SHOWN).map((h, i) => <li key={h.run_id}>Run {history.length - i}, {h.at ? <>judged at <span className="mono">{h.at}</span></> : 'judged at each market\u2019s own time'}</li>)}
      </ul>
      {history.length > SHOWN && <p className="small muted">And {history.length - SHOWN} more.</p>}
    </div>
  )
}
