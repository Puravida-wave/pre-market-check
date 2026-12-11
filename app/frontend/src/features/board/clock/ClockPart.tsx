import { hhmm } from '@shared/lib/clock'
import { useId } from 'react'
import '../../../components/part.css'
import '../../../components/words.css'
import { NOT_RECORDED } from '../../../components/NotRecorded'
import { Unread } from '../../../components/Unread'
import { couldNotRead, type Problem } from '../../../lib/problems'
import type { OverviewClock, OverviewRegion } from '../types'
import { ClockLane } from './ClockLane'
import { HourLabels } from './HourLabels'
import { UnzonedTimes } from './UnzonedTimes'
import './clock.css'

/** A moment of the day as the server gave it, or that it is not recorded: never a blank, which would read as a value. */
const timeOf = (iso: string | null): string => hhmm(iso) || NOT_RECORDED

/**
 * Today on each market's clock: one lane per region over the day in UTC, its sessions from open to close, the line of now and of the time the data
 * is as of, and the captures the checks wait for, each at the server's own time, over the server's whole hours. Each market carries what the clocks
 * report says of it. A time with no zone is listed under the lanes, never placed on them. What the server could not read of the clock is said under it.
 */
export function ClockPart({ clock, regions, problems }: { clock: OverviewClock; regions: readonly OverviewRegion[] | null; problems: readonly Problem[] }) {
  const id = useId()
  return (
    <section className="dx-part dx-clock" aria-labelledby={id}>
      <header className="dx-part-head">
        <h2 id={id}>Today on each market&apos;s clock</h2>
        <p className="dx-note">UTC · each region is judged on its own session, never another&apos;s</p>
      </header>
      <p className="dx-meta dx-clock-key">
        <span>From {timeOf(clock.from)} to {timeOf(clock.to)}</span>
        <span data-key="session">Session</span>
        <span data-key="now">Now {timeOf(clock.now)}</span>
        <span data-key="as-of">Data read as of {timeOf(clock.as_of)}</span>
        <span data-key="capture">A capture the checks wait for</span>
      </p>
      <HourLabels clock={clock} />
      <ol className="dx-lanes">
        {clock.lanes.map((lane) => (
          <ClockLane key={lane.region} lane={lane} clock={clock} markets={regions?.find((region) => region.region === lane.region)?.markets ?? null} />
        ))}
      </ol>
      <UnzonedTimes clock={clock} />
      {couldNotRead('clock', problems) && <Unread part="clock" problems={problems} />}
    </section>
  )
}
