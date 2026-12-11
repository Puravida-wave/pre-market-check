import { Button } from '@shared/ui/ui'
import type { Running } from '../../../api/live'
import { usePanels } from '../../../app/layout/panels'
import { byWords } from '../../../lib/processWords'
import { Seconds } from '../../../components/Seconds'
import { StopRunning } from './StopRunning'
import { stepWords } from './liveWords'

/**
 * One process that runs: its title, where it is (the step the server names, or its own sentence when it has none), the seconds it has run, who started
 * it, and two buttons: Stop when the server says it can be stopped, and Open, which opens it in the Processes panel with everything it printed.
 */
export function RunningRow({ running, read }: { running: Running; read: number }) {
  const { openProcesses } = usePanels()
  return (
    <li className="dx-live-running">
      <div className="dx-live-head">
        <b className="dx-live-title">{running.title}</b>
        <span className="dx-live-actions">
          <StopRunning running={running} />
          <Button small aria-label={`Open ${running.title}`} onClick={() => openProcesses(running.process)}>Open</Button>
        </span>
      </div>
      <p className="dx-live-where">{running.step === null ? running.sentence : stepWords(running.step)}</p>
      <p className="dx-live-meta">
        <Seconds key={read} from={running.seconds} />
        <span>{byWords(running.by)}</span>
      </p>
    </li>
  )
}
