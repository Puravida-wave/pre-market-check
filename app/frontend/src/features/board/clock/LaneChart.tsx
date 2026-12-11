import type { ClockLane, OverviewClock } from '../types'
import { ChartMark } from './ChartMark'
import { DAY_MINUTES } from './dayLine'
import { DueWindow } from './DueWindow'

/**
 * One region's day as a line of time that starts at the server's first open and is one day long. A session is drawn from its open to its close and
 * the window each capture is due in from its start to the capture; now, the time the data is as of and each capture are marks. Every place is the
 * server's own, its minutes from the first open: the page works out none. With no first open there is no line to draw on. The words under it say the
 * same, so the chart is not read out.
 */
export function LaneChart({ lane, clock }: { lane: ClockLane; clock: OverviewClock }) {
  if (clock.from === null) return null
  return (
    <svg className="dx-lane-chart" viewBox={`0 0 ${DAY_MINUTES} 10`} preserveAspectRatio="none" aria-hidden="true">
      {clock.hours.map((hour) => <ChartMark key={hour.at} x={hour.minute} kind="hour" />)}
      {lane.sessions.map((session) => (
        <line key={session.mic} className="dx-chart-session" x1={session.open_minute} x2={session.close_minute} y1={5} y2={5}
          vectorEffect="non-scaling-stroke" />
      ))}
      {lane.captures.map((capture) => <DueWindow key={`due:${capture.mic}:${capture.at}`} capture={capture} />)}
      {lane.captures.map((capture) => <ChartMark key={`${capture.mic}:${capture.at}`} x={capture.at_minute} kind="capture" />)}
      <ChartMark x={clock.as_of_minute} kind="as-of" />
      <ChartMark x={clock.now_minute} kind="now" />
    </svg>
  )
}
