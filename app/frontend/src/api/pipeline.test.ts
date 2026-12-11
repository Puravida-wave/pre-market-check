import { describe, expect, it } from 'vitest'
import { aRunPipeline, aStep, stepsWithAgentsAtWork } from '../test/runSteps'
import { agentsWorking } from './pipeline'

describe('whether the agents work, as the pipeline says it', () => {
  it('is true while a step is at work', () => {
    expect(agentsWorking(aRunPipeline({ steps: stepsWithAgentsAtWork() }))).toBe(true)
  })

  it('is false when every step is done, waiting, idle, failed or out of date', () => {
    const steps = (['done', 'waiting', 'idle', 'failed', 'out_of_date'] as const).map((status, at) => aStep({ n: at + 1, key: status, status }))
    expect(agentsWorking(aRunPipeline({ steps }))).toBe(false)
  })

  it('is false for a day with no step', () => {
    expect(agentsWorking(aRunPipeline({ steps: [] }))).toBe(false)
  })
})
