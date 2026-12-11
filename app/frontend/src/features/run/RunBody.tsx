import type { UseQueryResult } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'
import type { Agents } from '../../api/agents'
import type { Logs } from '../../api/logs'
import type { Pipeline } from '../../api/pipeline'
import { StepOutputDialog } from '../../components/StepOutputDialog'
import { FleetCards } from './FleetCards'
import { RunControls } from './RunControls'
import { RunsPart } from './RunsPart'
import { SchedulerPart } from './SchedulerPart'
import { StepsPart } from './StepsPart'

interface RunBodyProps {
  pipeline: Pipeline
  logs: UseQueryResult<Logs>
  agents: UseQueryResult<Agents>
}

/**
 * The cards of Run, top to bottom: the fleet (the diagram, the team and what the agents are doing now), the controls, the scheduler, the steps and the
 * runs. A step's output opens in a dialog when the address names the step (`#/run/<key>`), from a row of the table or from the Run steps panel; closing
 * it goes back to `#/run`. An agent opens in the fleet's panel when the address names it (`#/run/agents/<name>`). The pipeline, the team and the day's
 * log are each read once, by the screen.
 */
export function RunBody({ pipeline, logs, agents }: RunBodyProps) {
  const { sub } = useParams()
  const navigate = useNavigate()
  const opened = pipeline.steps.find((step) => step.key === sub) ?? null
  return (
    <>
      <FleetCards agents={agents} pipeline={pipeline} logs={logs} />
      <RunControls pipeline={pipeline} />
      <SchedulerPart />
      <StepsPart pipeline={pipeline} />
      <RunsPart logs={logs} history={pipeline.history} />
      <StepOutputDialog step={opened} onClose={() => void navigate('/run')} />
    </>
  )
}
