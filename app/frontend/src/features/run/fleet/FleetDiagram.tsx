import type { Agents, TeamAgent } from '../../../api/agents'
import type { Pipeline } from '../../../api/pipeline'
import { RECHECK_WORDS } from '../../../lib/fleetWords'
import { AgentsRow } from './AgentsRow'
import { agentsOf, codeSteps, EVENTS, gatesOfTeam, gatesOn, otherGates, STEP, stepsOf, type Gate } from './fleet'
import { FleetStage } from './FleetStage'
import { GatesRow } from './GatesRow'
import { StepList } from './StepList'
import { StepsBox } from './StepsBox'

interface FleetDiagramProps {
  team: Agents
  /** The steps of the run as the server listed them: a stage whose step it does not list says that it is not recorded. */
  pipeline: Pipeline
  onAgent: (agent: TeamAgent) => void
  onGate: (gate: Gate) => void
}

/** The name of the phase workflow.json gives the first step of code, or nothing when there is none: the stage is then called by the mark's word. */
const phaseName = (pipeline: Pipeline): string | undefined => {
  const first = codeSteps(pipeline)[0]
  return first === undefined ? undefined : pipeline.blocks.find((block) => block.steps.includes(first.n))?.name
}

/**
 * The flow of a run, from the checks to a person, as a list of stages with an arrow between each: code finds what is wrong; the lead takes it; four
 * helper subagents investigate, read-only, each with its stream's checks; the guard stands in front of every call and a check when a helper ends; the
 * lead links the findings and drafts; code checks every number; the judge, a separate agent, marks the drafts; a person decides; and a recheck starts
 * the lead again. Every step, figure and word is the server's; what it did not give is "not recorded".
 */
export function FleetDiagram({ team, pipeline, onAgent, onGate }: FleetDiagramProps) {
  const gates = gatesOfTeam(team)
  const guarded = team.agents.filter((agent) => agent.role !== 'judge')
  const others = otherGates(gates)
  return (
    <ol className="dx-fleet" aria-label="The fleet, in the order a run goes">
      <FleetStage name="code"><StepsBox title={phaseName(pipeline) ?? 'Code'} who="code" steps={codeSteps(pipeline)} /></FleetStage>
      <FleetStage name="lead">
        <AgentsRow agents={agentsOf(team, 'lead')} none="The server listed no lead agent." onOpen={onAgent} />
        <StepList steps={stepsOf(pipeline, [STEP.lead])} />
      </FleetStage>
      <FleetStage name="helpers">
        <AgentsRow agents={agentsOf(team, 'helper')} none="The server listed no helper subagent." onOpen={onAgent} />
        <StepList steps={stepsOf(pipeline, [STEP.helpers])} />
        <GatesRow gates={gatesOn(gates, EVENTS.afterHelpers)} guarded={guarded} onOpen={onGate} />
      </FleetStage>
      <FleetStage name="findings">
        <StepsBox title="The lead links the findings and drafts" who="agent" steps={stepsOf(pipeline, [STEP.link, STEP.draft])} />
        <GatesRow gates={gatesOn(gates, EVENTS.afterLead)} guarded={guarded} onOpen={onGate} />
      </FleetStage>
      <FleetStage name="number"><StepsBox title="Code checks every number" who="code" steps={stepsOf(pipeline, [STEP.number])} /></FleetStage>
      <FleetStage name="judge">
        <AgentsRow agents={agentsOf(team, 'judge')} none="The server listed no judge." onOpen={onAgent} />
        <StepList steps={stepsOf(pipeline, [STEP.judge])} />
      </FleetStage>
      <FleetStage name="person"><StepsBox title="A person decides" who="person" steps={stepsOf(pipeline, [STEP.approve, STEP.trade])} /></FleetStage>
      {others.length > 0 && <FleetStage name="other"><GatesRow gates={others} guarded={guarded} onOpen={onGate} /></FleetStage>}
      <FleetStage name="recheck" last>
        <StepsBox title="Recheck: code, then the lead again" steps={stepsOf(pipeline, [STEP.recheck])} note={RECHECK_WORDS} />
      </FleetStage>
    </ol>
  )
}
