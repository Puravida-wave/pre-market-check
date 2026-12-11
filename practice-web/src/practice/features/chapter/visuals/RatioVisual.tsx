import type { RatioVisual as Data } from '../../../happened/visuals/types'
import { Frame, Panel } from './Frame'

const TICKS = [0, 0.25, 0.5, 0.75, 1]
const pct = (ratio: number): string => `${Math.max(0, Math.min(1, ratio)) * 100}%`

/** Approved divided by requested, one bar for each broker, with the desk's limit drawn across when a person has set it. */
export function RatioVisual({ data }: { data: Data }) {
  return (
    <Frame summary={data.summary} className="visual-ratio">
      <Panel title="Approved ÷ requested, worked out by code" aside={<code className="cite">borrow_check.csv · lines {data.rows[0]?.line} to {data.rows[data.rows.length - 1]?.line}</code>}>
        <div className="ratio" style={data.limit ? ({ '--limit': Math.max(0, Math.min(1, data.limit.value)) } as React.CSSProperties) : undefined}>
          {data.limit && <p className="ratio-limit-label"><span>Your limit, set by {data.limit.setBy} ({data.limit.value.toFixed(2)})</span></p>}
          <ul className="ratio-rows">
            {data.rows.map((r) => (
              <li key={r.line} data-tone={r.tone} data-blank={r.ratio === null || undefined}>
                <span className="ratio-bank">{r.bank}</span>
                <span className="ratio-track" aria-hidden="true">
                  {r.ratio === null ? <span className="ratio-none">No answer yet: no ratio is worked out</span> : <span className="ratio-bar" style={{ width: pct(r.ratio) }} />}
                </span>
                <span className="ratio-value">{r.ratio === null ? <span className="sr-only">no ratio</span> : r.ratio.toFixed(2)}<span className="ratio-chip">{r.chip.label}</span></span>
              </li>
            ))}
          </ul>
          {data.limit && <span className="ratio-limit" aria-hidden="true" />}
          <div className="ratio-axis" aria-hidden="true">{TICKS.map((t) => <span key={t} style={{ left: pct(t) }}>{t.toFixed(2)}</span>)}</div>
        </div>
        {data.note && <p className="vnote">{data.note}</p>}
        <div className="ratio-code">
          {data.sum && <div><h4>The sum, in code</h4><pre>{data.sum}</pre></div>}
          <div><h4>The limit, in settings</h4><pre>{data.limitText}</pre></div>
        </div>
      </Panel>
    </Frame>
  )
}
