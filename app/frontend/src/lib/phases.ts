import type { Pipeline, PipelineStep } from '../api/pipeline'

/** One phase of the run with its steps. */
export interface Phase {
  /** What tells the phase from the others. */
  key: string
  /** The number workflow.json gives the phase, or null when it gives none: the page makes no number up. */
  number: number | null
  name: string
  /** The one line workflow.json says of the phase ("No AI in this phase."). */
  message: string
  steps: PipelineStep[]
}

/** The name of the phase that holds the steps no phase of workflow.json names: they are still shown, never left out. */
export const OTHER_STEPS = 'Other steps'

/**
 * The phases of the run with their steps, as GET /pipeline lists them: each phase's steps in the phase's own order. A step a phase names that the
 * server did not list is not drawn, and a step no phase names comes after them, in a phase of its own. The page adds no step and no phase of its own
 * saying.
 */
export function phasesOf(pipeline: Pipeline): Phase[] {
  const named = pipeline.blocks.map((block) => ({
    key: String(block.id),
    number: typeof block.id === 'number' ? block.id : null,
    name: block.name,
    message: block.message,
    steps: block.steps.flatMap((n) => pipeline.steps.filter((step) => step.n === n)),
  }))
  const listed = new Set(pipeline.blocks.flatMap((block) => block.steps))
  const loose = pipeline.steps.filter((step) => !listed.has(step.n))
  return loose.length === 0 ? named : [...named, { key: 'other', number: null, name: OTHER_STEPS, message: '', steps: loose }]
}
