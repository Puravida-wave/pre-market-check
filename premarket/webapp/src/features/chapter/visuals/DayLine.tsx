import type { DayLineData, DayRow } from '../../../happened/visuals/types'

const DAY = 24 * 60
const pct = (minutes: number): string => `${Math.max(0, Math.min(100, (minutes / DAY) * 100))}%`
const TICKS = [0, 6, 12, 18, 24]

function Row({ row }: { row: DayRow }) {
  return (
    <div className="dayline-row" data-marks={row.marks.length > 0 || undefined}>
      <div className="dayline-label">
        <b>{row.label}</b>
        {row.chip && <span className="dayline-chip" data-tone={row.chip.tone}><i aria-hidden="true" />{row.chip.label}</span>}
        {row.detail && <span className="dayline-detail">{row.detail}</span>}
        {row.holiday && <span className="dayline-holiday">{row.holiday}</span>}
      </div>
      <div className="dayline-track" aria-hidden="true">
        {row.segments.map((s, i) => <span key={i} className="dayline-seg" data-tone={s.tone} style={{ left: pct(s.from), width: pct(s.to - s.from) }}>{s.text}</span>)}
        {row.marks.map((m, i) => (
          <span key={i} className="dayline-mark" data-tone={m.tone} data-low={i % 2 === 1 || undefined} style={{ left: pct(m.at) }}><i />{m.text}</span>
        ))}
      </div>
    </div>
  )
}

/** A day of 24 hours in UTC, one row for each market or job, and a NOW line when the clock is known. The words are in the labels beside it. */
export function DayLine({ data }: { data: DayLineData }) {
  return (
    <div className="dayline" style={data.now ? ({ '--now': Math.max(0, Math.min(1, data.now.at / DAY)) } as React.CSSProperties) : undefined}>
      <div className="dayline-axis" aria-hidden="true">
        <span>UTC</span>
        <div>{TICKS.map((h) => <span key={h} style={{ left: pct(h * 60) }}>{String(h).padStart(2, '0')}:00</span>)}</div>
      </div>
      <div className="dayline-body" data-now={data.now !== null || undefined}>
        {data.rows.map((r) => <Row key={r.key} row={r} />)}
        {data.now && <div className="dayline-now" aria-hidden="true"><span>NOW {data.now.label}</span></div>}
      </div>
    </div>
  )
}
