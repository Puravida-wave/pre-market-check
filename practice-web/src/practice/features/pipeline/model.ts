import type { ActivityEvent, RunState, StepStatus, StepValidation, Who, Workflow } from '../../../shared/api/types'
import { isBlocked } from '../../../shared/lib/format'
import { formatRoute } from '../../lib/route'
import { STATUS_LABEL, normaliseSteps } from '../../../shared/lib/steps'
import { isBuiltIn } from './builds'

/** The short name of each step on the strip: a word or two a person reads at a glance. The long names are in the system view. */
export const SHORT: Record<string, string> = {
  trigger: 'Start', context: 'Markets', load: 'Load', checks: 'Checks', classify: 'States', findings: 'Evidence', chief: 'Hand over',
  investigate: 'Investigate', correlate: 'Join', drafts: 'Drafts', cite: 'Numbers', judge: 'Judges', approval: 'Approve', hold_or_trade: 'Hold or trade', recheck: 'Recheck', remember: 'Remember',
}

const WHO_DOES: Record<Who, string> = { code: 'Code does this step', agent: 'Claude does this step', person: 'A person does this step' }

/** The three headings of the strip, in the order the work flows, and who each is for. */
const WHO_ORDER: Who[] = ['code', 'agent', 'person']

/** The three headings of the strip. */
const GROUP_TITLE: Record<string, string> = { code: 'Code', agent: 'Claude', person: 'Person' }

export interface PipelineStep {
  key: string
  name: string
  who: Who
  status: StepStatus
  /** This chapter builds the step. */
  built: boolean
  /** Where a click goes: the step in the system view, or the chapter that is about it. */
  href: string
  /** What a screen reader hears: the name, who does it, where it stands, and whether this chapter builds it. */
  label: string
}

interface PipelineGroup {
  id: string
  title: string
  steps: PipelineStep[]
}

interface GuardBand {
  built: boolean
  /** "3 calls stopped so far", or that nothing has been stopped. */
  detail: string
  href: string
  label: string
}

export interface PipelineModel {
  groups: PipelineGroup[]
  guard: GuardBand
  scoring: PipelineStep
  summary: string
}

/** What a screen reader hears and what shows on hover: the name, who does it, where it stands, what it checked about itself, and whether this chapter builds it. */
const describe = (name: string, who: Who, status: StepStatus, built: boolean, validation?: StepValidation): string =>
  `${name}. ${WHO_DOES[who]}. ${STATUS_LABEL[status]}.${validation ? ` ${validation.ok ? 'Checked' : 'Not in order'}: ${validation.check}.` : ''}${built ? ' Built in this chapter.' : ''}`

/**
 * The run's steps in order, grouped Code, Claude, Person, each with its live state; the guard under the agent's steps; scoring after the run.
 * `scored` is whether the run has been scored for real: a scorecard from a run with the agent's findings, against an answer key.
 */
export function buildPipeline(chapter: number, run: RunState | null, workflow: Workflow | null, activity: ActivityEvent[], scored: boolean): PipelineModel {
  const steps = normaliseSteps(workflow, run?.steps)
    // Each step sits under who does it, as workflow.json says: the number check, the recheck and the remembering are Code's, so they are under Code, in step order.
  const groups = WHO_ORDER.map((who): PipelineGroup => ({
    id: who,
    title: GROUP_TITLE[who] ?? who,
    steps: steps.filter((step) => step.who === who).map((step): PipelineStep => {
      const name = SHORT[step.key] ?? step.name
      const built = isBuiltIn(chapter, step.key)
      return { key: step.key, name, who: step.who, status: step.status, built, href: formatRoute({ view: 'system', step: step.n }), label: describe(name, step.who, step.status, built, step.validation) }
    }),
  }))
  const blocked = activity.filter(isBlocked).length
  const guardBuilt = isBuiltIn(chapter, 'guard')
  const detail = blocked === 0 ? 'nothing stopped yet' : `${blocked} ${blocked === 1 ? 'call' : 'calls'} stopped`
  const scoringStatus: StepStatus = scored ? 'done' : 'idle'
  const scoringBuilt = isBuiltIn(chapter, 'scoring')
  const done = steps.filter((s) => s.status === 'done').length
  const built = [...groups.flatMap((g) => g.steps).filter((s) => s.built).map((s) => s.name), ...(guardBuilt ? ['the guard'] : []), ...(scoringBuilt ? ['scoring'] : [])]
  return {
    groups,
    guard: { built: guardBuilt, detail, href: formatRoute({ view: 'chapter', chapter: 5, task: 2 }), label: `The guard checks every action before it runs, ${detail}.${guardBuilt ? ' Built in this chapter.' : ''}` },
    scoring: { key: 'scoring', name: 'Scoring', who: 'code', status: scoringStatus, built: scoringBuilt, href: formatRoute({ view: 'chapter', chapter: 7, task: 1 }), label: describe('Scoring', 'code', scoringStatus, scoringBuilt) },
    summary: `The pipeline: ${done} of ${steps.length} steps done.${built.length ? ` Built in this chapter: ${built.join(', ')}.` : ''}`,
  }
}
