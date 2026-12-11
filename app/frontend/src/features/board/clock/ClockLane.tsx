import { hhmm } from '@shared/lib/clock'
import { STATUS_WORDS } from '../marketWords'
import type { ClockLane as Lane, OverviewClock, RegionMarket } from '../types'
import { ClockReportLine } from './ClockReportLine'
import { LaneChart } from './LaneChart'

/** "XLON open 08:00 to 16:30", and each capture with the time its market is due from, in the server's times. */
function laneWords(lane: Lane): string {
  const sessions = lane.sessions.map((session) => `${session.mic} open ${hhmm(session.open_utc)} to ${hhmm(session.close_utc)}`)
  const captures = lane.captures.map((capture) => `${capture.mic} capture ${hhmm(capture.at)}${capture.due_from ? `, due from ${hhmm(capture.due_from)}` : ''}`)
  return [...sessions, ...captures].join(' · ') || 'No session today.'
}

/** One region's lane: its markets and their status, the chart of its day, the same in words, and what the clocks report says of each market. */
export function ClockLane({ lane, clock, markets }: { lane: Lane; clock: OverviewClock; markets: readonly RegionMarket[] | null }) {
  const mics = lane.sessions.map((session) => session.mic)
  return (
    <li className="dx-lane" aria-label={`${lane.region} on the clock`}>
      <p className="dx-lane-name">
        <b>{lane.region}</b>
        {markets?.map((market) => (
          <span key={market.mic} className="dx-lane-status" data-status={market.status}>{market.name} {STATUS_WORDS[market.status]}</span>
        ))}
      </p>
      <LaneChart lane={lane} clock={clock} />
      <p className="dx-lane-words">{laneWords(lane)}</p>
      {clock.markets?.filter((report) => mics.includes(report.mic)).map((report) => <ClockReportLine key={report.mic} report={report} />)}
    </li>
  )
}
