import { Icon } from '../../../../shared/ui/Icon'
import type { ChangeVisual as Change, ScoreVisual as Data } from '../../../happened/visuals/types'
import { Frame, Panel } from './Frame'

function Mark({ ok, text, late = false }: { ok: boolean; text: string; late?: boolean }) {
  if (late) return <span className="mark" data-ok="late"><Icon name="refresh" size={14} strokeWidth={2.6} /><span>Out of date</span></span>
  return <span className="mark" data-ok={ok}><Icon name={ok ? 'check' : 'x'} size={14} strokeWidth={2.6} /><span>{ok ? text : 'Missed'}</span></span>
}

/** Each line of your answer key against the run: was it found, with the right outcome, to the right owner. */
export function ScoreVisual({ data }: { data: Data }) {
  return (
    <Frame summary={data.summary} className="visual-score">
      <Panel title="Your answer key, scored line by line" aside={data.totals && <span className="cite">found {data.totals.found} · outcome {data.totals.outcome} · owner {data.totals.owner}</span>}>
        {data.lines.length > 0 ? (
          <div className="vtable-wrap">
            <table className="vtable">
              <thead><tr><th scope="col">Your line</th><th scope="col">Found</th><th scope="col">Outcome</th><th scope="col">Owner</th></tr></thead>
              <tbody>
                {data.lines.map((l) => (
                  <tr key={l.label}>
                    <th scope="row">{l.label}</th>
                    <td><Mark ok={l.found} text="Found" /></td>
                    <td><Mark ok={l.outcome.ok} late={l.outcome.outOfDate} text={l.outcome.expected} /></td>
                    <td><Mark ok={l.owner.ok} text={l.owner.expected} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="vnote">The scorer counted the lines, but your answer key or the findings are not on screen to show them one by one.</p>}
      </Panel>
    </Frame>
  )
}

/** The same item at the two clocks: what it was, and what it is. */
export function ChangeVisual({ data }: { data: Change }) {
  return (
    <Frame summary={data.summary} className="visual-change">
      <Panel title="What changed between the two runs">
        <div className="change">
          <div className="change-side"><small>{data.before.clock}</small><b>{data.name}</b><span className="change-state">{data.before.label}</span></div>
          <span className="change-arrow" aria-hidden="true">→</span>
          <div className="change-side" data-blocking={data.after.blocking || undefined}><small>{data.after.clock}</small><b>{data.name}</b><span className="change-state">{data.after.label}</span><span>Owner: {data.owner}</span></div>
        </div>
      </Panel>
    </Frame>
  )
}
