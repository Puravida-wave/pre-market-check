import type { AgentHook, AgentRole, Agents, TeamAgent } from '../../../api/agents'
import type { Pipeline, PipelineStep } from '../../../api/pipeline'
import { uniqueKeys } from '../../../lib/rowKeys'

/** The steps of workflow.json the fleet stands between, by the key workflow.json gives each: a key stays where a number may move. */
export const STEP = {
  lead: 'chief',
  helpers: 'investigate',
  link: 'correlate',
  draft: 'drafts',
  number: 'cite',
  judge: 'judge',
  approve: 'approval',
  trade: 'hold_or_trade',
  recheck: 'recheck',
} as const

/** A step of the pipeline by its key, or null when the pipeline does not list it: the diagram says it is not recorded. */
export const stepOf = (pipeline: Pipeline, key: string): PipelineStep | null => pipeline.steps.find((step) => step.key === key) ?? null

/** The steps of the pipeline for these keys, in the order of the keys, those it lists. */
export function stepsOf(pipeline: Pipeline, keys: readonly string[]): PipelineStep[] {
  return keys.flatMap((key) => {
    const step = stepOf(pipeline, key)
    return step === null ? [] : [step]
  })
}

/** What the code does before any agent: the steps of code that come before the lead's. Nothing when the pipeline does not list the lead's step. */
export function codeSteps(pipeline: Pipeline): PipelineStep[] {
  const lead = stepOf(pipeline, STEP.lead)
  return lead === null ? [] : pipeline.steps.filter((step) => step.who === 'code' && step.n < lead.n)
}

/** The agents of one role, in the server's order. */
export const agentsOf = (team: Agents, role: AgentRole): TeamAgent[] => team.agents.filter((agent) => agent.role === role)

/** The hooks that stand after the helpers in the flow: the guard on every call, and the check when a helper ends. */
const AFTER_HELPERS = ['PreToolUse', 'SubagentStop']
/** The hooks that stand after the lead takes the findings back: the check on an edit, and the checks when the lead ends. */
const AFTER_LEAD = ['PostToolUse', 'Stop']

/** A hook and what tells it from the others: the same file may be wired on more than one event. */
export interface Gate {
  key: string
  hook: AgentHook
}

/** Each hook with its key, in the settings' order. */
export function gatesOf(hooks: readonly AgentHook[]): Gate[] {
  const keys = uniqueKeys(hooks.map((hook) => [hook.event, hook.matcher, hook.file].join(' ')))
  return hooks.map((hook, at) => ({ key: keys[at] ?? hook.event, hook }))
}

/** The title of a hook's panel: the file it runs and the event it runs on; nothing when none is open. */
export const gateTitle = (gate: Gate | null): string => (gate === null ? '' : `${gate.hook.file ?? 'A hook'} on ${gate.hook.event}`)

/** The gates of the team's hooks, in the settings' order: none when the server could not read the settings. */
export const gatesOfTeam = (team: Agents): Gate[] => (team.hooks === null ? [] : gatesOf(team.hooks))

/** The gates of these events, in the settings' order. */
export const gatesOn = (gates: readonly Gate[], events: readonly string[]): Gate[] => gates.filter((gate) => events.includes(gate.hook.event))

/** The hooks of an event the diagram has no place for: they are still drawn, at its foot, never left out. */
export const otherGates = (gates: readonly Gate[]): Gate[] => gates.filter((gate) => ![...AFTER_HELPERS, ...AFTER_LEAD].includes(gate.hook.event))

export const EVENTS = { afterHelpers: AFTER_HELPERS, afterLead: AFTER_LEAD } as const
