import type { UseQueryResult } from '@tanstack/react-query'
import { FOLLOW_SECONDS } from '../../../api/follow'
import type { Logs } from '../../../api/logs'
import { ReadingLine } from '../../../components/ReadingLine'
import { Unread } from '../../../components/Unread'
import { AgentCalls } from './AgentCalls'
import { runOnShow, standingWords } from './followRun'
import { Subpart } from './Subpart'

const WORKING = `The agents are working. This part reads the log again every ${FOLLOW_SECONDS} seconds until they stop.`

/**
 * What the agents are doing now, under the team in the same card: their calls and runs from the day's timeline (`calls` and `agents`), since the run
 * started, newest first as the server gives them. While they work it is read again every 2 seconds, and when the run ends the part keeps the run's rows
 * and says how it ended, in the record's words. When the server could not read the runs, it cannot tell which calls are the run's: the part says so, in
 * the server's sentence, and draws no call.
 */
export function AgentsNowPart({ logs, working }: { logs: UseQueryResult<Logs>; working: boolean }) {
  const runs = logs.data?.agent_runs
  const shown = logs.data === undefined || runs === undefined || runs === null ? null : runOnShow(logs.data.timeline, runs, working)
  const line = shown === null ? null : standingWords(shown.rows, shown.ended, working)
  return (
    <Subpart title="What the agents are doing now" note={working ? WORKING : undefined}>
      <ReadingLine query={logs} what="the log of the agents" />
      {logs.data !== undefined && runs === null && <Unread part="agent_runs" problems={logs.data.problems} />}
      {line !== null && <p className="dx-meta">{line}</p>}
      {shown !== null && shown.rows.length > 0 && <AgentCalls rows={shown.rows} />}
    </Subpart>
  )
}
