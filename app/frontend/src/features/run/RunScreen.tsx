import { useFollowingTeam } from '../../api/agents'
import { useLogs } from '../../api/logs'
import { usePipeline } from '../../api/pipeline'
import { QueryScreen } from '../../components/QueryScreen'
import { RunBody } from './RunBody'
import './run.css'

/**
 * Run, top to bottom: the fleet of agents as a diagram, the team as a table with what the agents are doing now under it, the controls of the run, the
 * scheduler, the steps in their phases, and the runs of the agents with the earlier ones under them: six cards. The first sentence is the server's. The
 * team, the pipeline and the day's log (newest first, as the Logs screen reads it) are each read once for the screen, and again every 2 seconds, by one
 * timer, while the agents or a recheck work.
 */
export function RunScreen() {
  const pipeline = usePipeline()
  const logs = useLogs('newest')
  const agents = useFollowingTeam('newest')
  return (
    <QueryScreen query={pipeline} what="The run" title="Run" answer={(run) => run.where}>
      {(run) => <RunBody pipeline={run} logs={logs} agents={agents} />}
    </QueryScreen>
  )
}
