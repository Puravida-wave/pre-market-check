import { useControls } from '../api/controls'
import { ReadingLine } from './ReadingLine'
import { RunLimitLine } from './RunLimitLine'
import { Unread } from './Unread'

/**
 * What one run of the agents is allowed, as the job card holds it in GET /controls (`run_limits`): the one reading of it, for every dialog that starts the
 * agents. While it is read it says so, and when the server could not read it, it says the server's sentence and gives no limit of its own.
 */
export function RunAllowed() {
  const controls = useControls()
  const got = controls.data
  return (
    <>
      <ReadingLine query={controls} what="what a run is allowed" />
      {got !== undefined && (got.run_limits === null
        ? <Unread part="run_limits" problems={got.problems} />
        : <RunLimitLine limits={got.run_limits} budget={got.spend === null ? null : got.spend.budget_per_run_usd} />)}
    </>
  )
}
