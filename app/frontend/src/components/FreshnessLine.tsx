import { formatUtc } from '@shared/lib/format'
import { useMorning } from '../api/morning'
import { useProcesses, type Process } from '../api/processes'
import { byWords } from '../lib/processWords'
import { NOT_RECORDED } from './NotRecorded'
import './freshness.css'

/** The kinds of process that make a run of the day: the checks, and a saved run put back in their place. */
const MAKES_A_RUN: readonly Process['kind'][] = ['checks', 'saved_run']

/** What the data is as of when the run was not judged at one time of day: each market at its own. */
const EACH_ITS_OWN = 'each market at its own time'

/**
 * How fresh the data of a desk screen is, in one line, in the server's words: the time the data is as of, when the checks were done, and who started
 * them. The time and the start are the morning's own record of the run. Who started it is read from the processes the App started: the newest of the
 * checks that are done. A run the App has no process for, one made from the command line, says it is not recorded, and a process that is still running
 * is not the run that was last made. Each of the three is a label and a fact, "Started by: not recorded", so that a missing fact never reads as part of
 * the label. While the morning is read again in the background it says so, quietly, at the end of the line: "Updating…". Said once on each desk
 * screen, and nowhere else: the Engine room has the strip.
 */
export function FreshnessLine() {
  const morning = useMorning()
  const processes = useProcesses()
  if (morning.data === undefined) {
    return <p className="dx-freshness">{morning.isError ? `The run could not be read: ${morning.error.message}` : 'Reading the run.'}</p>
  }
  const { run } = morning.data
  if (run === null) return <p className="dx-freshness">No run for this day yet.</p>
  const made = processes.data?.processes.find((one) => MAKES_A_RUN.includes(one.kind) && one.state === 'done')
  const who = processes.data === undefined ? 'being read' : made === undefined ? NOT_RECORDED : byWords(made.by)
  const done = run.started_at === null ? NOT_RECORDED : formatUtc(run.started_at)
  return (
    <p className="dx-freshness">
      <b>Data as of: {run.at ?? EACH_ITS_OWN}</b>
      {' · '}Checks done: {done}{' · '}Started by: {who}
      {morning.isFetching && <span className="dx-updating">{' · '}Updating…</span>}
    </p>
  )
}
