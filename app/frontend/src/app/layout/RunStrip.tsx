import { hhmm } from '@shared/lib/clock'
import { useControls } from '../../api/controls'
import { useLive } from '../../api/live'
import { useMorning } from '../../api/morning'
import { useScheduler } from '../../api/scheduler'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { useDay } from '../../lib/day'
import { usePanels } from './panels'
import { ProcessesButton } from './ProcessesButton'
import { StripTime } from './StripTime'
import { nextJob, notesWords } from './stripWords'

/**
 * Where the run stands, in one line under the bar of the Engine room: the run and its phase, the time the data is as of, when the checks ran, when the
 * agents' notes were written, the scheduler's next job and the pinned model, each the server's. Then the three panels that open over a screen, the steps
 * of the run, the processes the App started (with how many run now) and the Terminal: each button is pressed while its panel is open, and a second
 * press closes the steps or the processes, or hides the Terminal with its lines kept. The desk's screens have no strip: they say how fresh the data is
 * in their own line, and the bar holds their Processes button.
 */
export function RunStrip() {
  const { steps, openSteps, closeSteps, terminal, setTerminal } = usePanels()
  const morning = useMorning()
  const scheduler = useScheduler()
  const controls = useControls()
  const live = useLive(useDay())
  const run = morning.data?.run ?? null
  const agent = morning.data?.agent ?? null
  const model = controls.data?.run_limits?.model ?? null
  const terminalOpen = terminal === 'open'
  return (
    <div className="dx-strip" role="group" aria-label="Where the run stands">
      {morning.data === undefined && (
        <p className="dx-strip-cell">{morning.isError ? `The run could not be read: ${morning.error.message}` : 'Reading the run.'}</p>
      )}
      {morning.data !== undefined && run === null && <p className="dx-strip-cell"><b>No run for this day yet.</b></p>}
      {run !== null && (
        <>
          <p className="dx-strip-cell"><b>Run {run.run_id ?? NOT_RECORDED}</b></p>
          <StripTime label="Phase">{run.phase ?? NOT_RECORDED}</StripTime>
          <StripTime label="Data as of">{run.at ?? 'each market at its own time'}</StripTime>
          <StripTime label="Code checks done">{run.started_at === null ? NOT_RECORDED : hhmm(run.started_at)}</StripTime>
        </>
      )}
      {agent !== null && <StripTime label="AI notes">{notesWords(agent, live.data?.running)}</StripTime>}
      {scheduler.data !== undefined && <StripTime label="Next job">{nextJob(scheduler.data)}</StripTime>}
      {model !== null && <StripTime label="Model">{model}</StripTime>}
      <span className="dx-strip-gap" />
      <button type="button" className="btn btn-sm dx-strip-btn" aria-pressed={steps} onClick={steps ? closeSteps : openSteps}>
        <span className="dx-three" aria-hidden="true" />Run steps
      </button>
      <ProcessesButton className="btn btn-sm dx-strip-btn" />
      <button type="button" className="btn btn-sm dx-strip-btn" aria-pressed={terminalOpen} onClick={() => setTerminal(terminalOpen ? 'hidden' : 'open')}>
        <span aria-hidden="true">&gt;_</span> Terminal
      </button>
    </div>
  )
}
