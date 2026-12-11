import { useFollowingTeam } from '../../api/agents'
import type { PipelineStep } from '../../api/pipeline'
import { usePipeline } from '../../api/pipeline'
import { runningOf, useProcesses } from '../../api/processes'
import { ReadingLine } from '../../components/ReadingLine'
import { hrefOf } from '../../lib/hash'
import { phasesOf } from '../../lib/phases'
import type { AgentsAsk } from '../tools/RunAgentsButton'
import { PhaseOfRun } from './PhaseOfRun'
import { EVIDENCE_STEP } from './stepExtras'
import { WhoLegend } from './WhoLegend'

interface StepsOfRunProps {
  /** A click on a step: its output opens in a dialog of its own, and this panel closes first, so that no dialog opens inside another. */
  onPick: (step: PipelineStep) => void
  /** Run the agents or Stop them was pressed on the lead's step: the panel closes first, for the same reason, and the dialog opens. */
  onAsk: (ask: AgentsAsk) => void
  /** The link to the logs leaves the panel. */
  onLeave: () => void
}

/**
 * What the Run steps panel holds: where the run stands in the server's sentence (while the checks run, the process's own sentence of the step it is
 * at), what each mark means, and every phase with its steps, as GET /pipeline lists them. The pipeline, the processes and the team are read again while
 * a run goes on, so the steps move as it does. The page adds no step and no phase and counts none. A line at its foot says what holds when the AI is
 * down, and this run's logs are one link away.
 */
export function StepsOfRun({ onPick, onAsk, onLeave }: StepsOfRunProps) {
  const pipeline = usePipeline()
  const processes = useProcesses()
  const team = useFollowingTeam()
  if (pipeline.data === undefined) return <div className="dx-rs"><ReadingLine query={pipeline} what="the steps of the run" /></div>
  const got = pipeline.data
  const checks = processes.data === undefined ? null : runningOf(processes.data, 'checks')
  const ready = got.steps.some((step) => step.key === EVIDENCE_STEP && step.status === 'done')
  const extras = { team, onAsk, evidenceReady: ready, live: checks?.steps ?? null }
  return (
    <div className="dx-rs">
      <p className="dx-rs-intro">{checks === null ? `${got.where} ${got.one_line}` : checks.sentence}</p>
      <WhoLegend />
      {phasesOf(got).map((phase) => <PhaseOfRun key={phase.key} phase={phase} onPick={onPick} extras={extras} />)}
      <p className="dx-rs-foot">
        If the AI is down, the code&apos;s phase still runs and the board still fills. Each item is marked &quot;not looked into yet&quot; and still goes
        to a person.
      </p>
      <a className="dx-rs-logs" href={hrefOf('logs')} onClick={onLeave}>Open this run&apos;s logs <span aria-hidden="true">→</span></a>
    </div>
  )
}
