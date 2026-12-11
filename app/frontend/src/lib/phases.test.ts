import { describe, expect, it } from 'vitest'
import { aRunPipeline, aStep, PHASES, someSteps } from '../test/runSteps'
import { OTHER_STEPS, phasesOf } from './phases'

describe('the steps of the run in the phases of workflow.json', () => {
  it('lists each phase of the server with its steps in the phase\'s own order, and nothing the server did not give', () => {
    const phases = phasesOf(aRunPipeline())
    expect(phases.map((phase) => phase.name)).toEqual(PHASES.map((block) => block.name))
    expect(phases.map((phase) => phase.steps.map((step) => step.n))).toEqual([[1, 2], [7, 8], [13, 15]])
    expect(phases.map((phase) => phase.message)).toEqual(PHASES.map((block) => block.message))
  })

  it('does not draw a step that a phase names and the server did not list', () => {
    const phases = phasesOf(aRunPipeline({ steps: someSteps().filter((step) => step.n !== 8) }))
    expect(phases[1]?.steps.map((step) => step.n)).toEqual([7])
  })

  it('puts a step that no phase names in a phase of its own after the others, so it is never left out', () => {
    const phases = phasesOf(aRunPipeline({ steps: [...someSteps(), aStep({ n: 20, key: 'extra', name: 'Extra', block: 9 })] }))
    expect(phases.at(-1)).toMatchObject({ name: OTHER_STEPS, steps: [expect.objectContaining({ n: 20 })] })
    expect(phases).toHaveLength(PHASES.length + 1)
  })

  it('has no phase of other steps when every step is named', () => {
    expect(phasesOf(aRunPipeline()).map((phase) => phase.name)).not.toContain(OTHER_STEPS)
  })

  it('gives a phase the number workflow.json gives it, and the phase of other steps none', () => {
    const phases = phasesOf(aRunPipeline({ steps: [...someSteps(), aStep({ n: 20, key: 'extra', name: 'Extra', block: 9 })] }))
    expect(phases.map((phase) => phase.number)).toEqual([1, 2, 3, null])
  })

  it('tells phases apart by their own key', () => {
    const phases = phasesOf(aRunPipeline())
    expect(new Set(phases.map((phase) => phase.key)).size).toBe(phases.length)
  })
})
