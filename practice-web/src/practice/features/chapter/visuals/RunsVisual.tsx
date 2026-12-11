import type { RunsVisual as Data } from '../../../happened/visuals/types'
import { DayLine } from './DayLine'
import { Frame, Panel } from './Frame'

/** The next runs on a line of 24 hours against each market's open, and the three lines of the job card. */
export function RunsVisual({ data }: { data: Data }) {
  const { owner, deputy, readyBy } = data.card
  return (
    <Frame summary={data.summary} className="visual-runs">
      <Panel title="When it runs by itself, against each open">
        <DayLine data={data.line} />
        {data.note && <p className="vnote">{data.note}</p>}
      </Panel>
      <Panel title="The job card">
        <dl className="card-lines">
          <div><dt>Owner</dt><dd>{owner || <span className="none">not filled in</span>}</dd></div>
          <div><dt>Deputy</dt><dd>{deputy || <span className="none">not filled in</span>}</dd></div>
          <div><dt>Ready</dt><dd>{readyBy || <span className="none">not filled in</span>}</dd></div>
        </dl>
      </Panel>
    </Frame>
  )
}
