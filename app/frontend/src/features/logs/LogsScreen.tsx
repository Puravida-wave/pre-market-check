import { useDay } from '../../lib/day'
import { useLogs } from '../../api/logs'
import { QueryScreen } from '../../components/QueryScreen'
import { ExportLink } from './ExportLink'
import { FollowingRun } from './FollowingRun'
import { HistoryPart } from './HistoryPart'
import { LogsBody } from './LogsBody'
import { useFollowingRun } from './useFollowingRun'
import './logs.css'

/**
 * The one sentence under the title: what the table holds, in the design's words and the server's: its timeline is the day's, not one run's, and a day
 * may hold the lines of more than one run. No figure of the day is in it. The note under the table says that rows are only added, never edited.
 */
const WHAT_IT_HOLDS = "Everything that happened on this day, in order: every read, every check, every AI step and every person's action."

/**
 * Everything that happened on the day, as one table, newest first (it asks the server for that order and sorts nothing): every read, every check, every
 * AI step and every person's action, as the server built it. A row opens in a panel on the right, and the day's log can be exported for an audit. While
 * the agents run it reads the log again every 2 seconds, keeps the row that was selected, and says in one line that it is following the run. Under it,
 * the history kept for good.
 */
export function LogsScreen() {
  const logs = useLogs('newest')
  const run = useFollowingRun()
  const day = useDay()
  return (
    <QueryScreen query={logs} what="The logs" title="Logs" answer={() => WHAT_IT_HOLDS} aside={() => <ExportLink day={day} />}>
      {({ timeline, problems }) => (
        <>
          {run.following && <FollowingRun />}
          <LogsBody rows={timeline} problems={problems} day={run.day ?? day} />
          <HistoryPart key={day} />
        </>
      )}
    </QueryScreen>
  )
}
