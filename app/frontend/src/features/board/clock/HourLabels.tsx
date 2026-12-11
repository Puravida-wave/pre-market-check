import type { OverviewClock } from '../types'
import { DAY_MINUTES, HOUR_STRIP } from './dayLine'

/**
 * The labels of the clock's grid, each at its whole hour's place on the same line of the day as the lanes (the server's minutes from the first
 * open), in the server's words ("08:00"). The strip keeps its shape, so a label is never stretched. With no hour from the server there is no grid and
 * no label: the page works out no time of its own.
 */
export function HourLabels({ clock }: { clock: OverviewClock }) {
  if (clock.from === null || clock.hours.length === 0) return null
  return (
    <div className="dx-hours" aria-hidden="true">
      <svg viewBox={`0 0 ${DAY_MINUTES} ${HOUR_STRIP.height}`} preserveAspectRatio="xMinYMin meet">
        {clock.hours.map((hour) => (
          <text key={hour.at} x={hour.minute} y={HOUR_STRIP.line} fontSize={HOUR_STRIP.size} textAnchor="middle">{hour.label}</text>
        ))}
      </svg>
    </div>
  )
}
