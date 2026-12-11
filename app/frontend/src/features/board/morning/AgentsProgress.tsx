import type { Running } from '../../../api/live'
import { Seconds } from '../../../components/Seconds'

/**
 * The agents at work: the step the server says they are at, by its number, its count and its name, and the seconds the server counted, going up by
 * one until the page reads again. The bar is the browser's own determinate bar, given the step's number and the count of steps as the server gave
 * them: the page works out no share. It does not move by itself. A process with no step says the server's own sentence.
 */
export function AgentsProgress({ running, read }: { running: Running; read: number }) {
  const { step } = running
  const where = step === null ? running.sentence : `Step ${step.number} of ${step.of} · ${step.name}`
  return (
    <div className="dx-step-progress">
      <p>
        {where} · <Seconds key={read} from={running.seconds} />
      </p>
      {step !== null && <progress className="dx-bar" max={step.of} value={step.number} aria-label={`Step ${step.number} of ${step.of}`} />}
    </div>
  )
}
