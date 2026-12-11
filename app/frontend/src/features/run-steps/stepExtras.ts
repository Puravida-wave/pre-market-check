import type { UseQueryResult } from '@tanstack/react-query'
import type { Agents, AgentRole } from '../../api/agents'
import type { PipelineStep } from '../../api/pipeline'
import type { Process } from '../../api/processes'
import type { AgentsAsk } from '../tools/RunAgentsButton'

/** The steps of the run in which agents stand, by the key workflow.json gives each, and the kind of agent that does it. */
export const AGENTS_OF_STEP: Readonly<Record<string, AgentRole>> = { chief: 'lead', investigate: 'helper', judge: 'judge' }

/** The step whose output is the evidence sheet: once it is done the agents have what they need, and the panel offers to start them at the lead's step. */
export const EVIDENCE_STEP = 'findings'

/** What a step of the panel needs beside the step itself: the team that stands in it, how to ask for the agents, and the checks that run now. */
export interface StepExtras {
  /** The team, read as GET /agents says it, and read again while a run works. */
  team: UseQueryResult<Agents>
  /** Whether the evidence sheet is ready, as the step that writes it says: the agents can be started. */
  evidenceReady: boolean
  /** Run the agents or Stop them was pressed: the panel closes and the dialog opens. */
  onAsk: (ask: AgentsAsk) => void
  /** The steps of the checks that run now, as GET /processes gives them, or null when none runs: they stand in the place of the record's. */
  live: NonNullable<Process['steps']> | null
}

/** The step of the process that has the same number as a step of the run, or undefined. */
export const liveStepOf = (live: StepExtras['live'], step: PipelineStep) => live?.find((one) => one.n === step.n)
