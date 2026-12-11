import { useLive } from '../../../api/live'
import { LooseProblems } from '../../../components/LooseProblems'
import { ReadingLine } from '../../../components/ReadingLine'
import { useDay } from '../../../lib/day'
import { LiveLines } from './LiveLines'
import { RunningNow } from './RunningNow'
import './live.css'

/** The parts of the answer that the live log says in a place of their own. It has none, so whatever the server could not read is said at the top. */
const NOT_SAID_IN_PLACE: readonly string[] = []

/**
 * The live log of the day that is open: what runs now (a row for each process, with Stop and Open) over the lines of the log, oldest first and the newest
 * at the foot, followed as the server gives them. It assumes nothing of the screen that holds it: it fills the room it is given, a column with a height,
 * as Today's sidebar gives it.
 */
export function LiveLog() {
  const live = useLive(useDay())
  const { data } = live
  return (
    <div className="dx-live">
      <ReadingLine query={live} what="the logs" />
      {data !== undefined && (
        <>
          <LooseProblems problems={data.problems} shown={NOT_SAID_IN_PLACE} />
          <RunningNow running={data.running} read={live.dataUpdatedAt} />
          <LiveLines held={data} />
        </>
      )}
    </div>
  )
}
