import { describe, expect, it } from 'vitest'
import type { RunStep, StepStatus, Workflow } from '../api/types'
import { execLine, normaliseSteps, fillScenario } from './steps'

const workflow: Workflow = {
  blocks: [],
  steps: Array.from({ length: 13 }, (_, i) => ({
    n: i + 1, key: `k${i + 1}`, block: 1, name: `Step ${i + 1}`, who: 'code' as const, plain: '', command: '', writes: '', dies_without: '', production: '',
  })),
}

const step = (n: number, status: StepStatus, name = `Step ${n}`): RunStep => ({ n, key: `k${n}`, name, who: 'code', status, summary: '' })
const statusOf = (steps: RunStep[], n: number) => steps.find((s) => s.n === n)?.status

describe('normaliseSteps', () => {
  it('always returns the 13 steps and calls a step the server did not report idle', () => {
    const steps = normaliseSteps(workflow, [step(1, 'done'), step(4, 'active')])
    expect(steps).toHaveLength(13)
    expect(statusOf(steps, 1)).toBe('done')
    expect(statusOf(steps, 4)).toBe('active')
    expect(statusOf(steps, 13)).toBe('idle')
  })

  it('treats an unknown status as idle instead of passing it on', () => {
    const steps = normaliseSteps(workflow, [{ ...step(2, 'done'), status: 'finished' as StepStatus }])
    expect(statusOf(steps, 2)).toBe('idle')
  })

  it('keeps the recheck not started until a person has decided, whatever the server says', () => {
    const real: Workflow = { blocks: [], steps: ['approval', 'recheck'].map((key, i) => ({ n: i + 12, key, block: 1, name: key, who: 'code' as const, plain: '', command: '', writes: '', dies_without: '', production: '' })) }
    const reported = (approval: StepStatus, recheck: StepStatus): RunStep[] => [{ ...step(12, approval), key: 'approval' }, { ...step(13, recheck), key: 'recheck' }]
    expect(statusOf(normaliseSteps(real, reported('waiting', 'done')), 13)).toBe('idle')
    expect(statusOf(normaliseSteps(real, reported('idle', 'active')), 13)).toBe('idle')
    expect(statusOf(normaliseSteps(real, reported('done', 'done')), 13)).toBe('done')
    expect(statusOf(normaliseSteps(real, reported('done', 'active')), 13)).toBe('active')
  })

  it('carries what a step checked about itself, when the server sends it', () => {
    const steps = normaliseSteps(workflow, [{ ...step(3, 'done'), validation: { check: 'columns and row counts', ok: true, detail: '22 files' } }, step(4, 'done')])
    expect(steps.find((s) => s.n === 3)!.validation).toEqual({ check: 'columns and row counts', ok: true, detail: '22 files' })
    expect(steps.find((s) => s.n === 4)!.validation).toBeUndefined()
  })

  it('works before the workflow has loaded and when there is no run', () => {
    expect(normaliseSteps(null, null)).toHaveLength(13)
    expect(normaliseSteps(workflow, undefined).every((s) => s.status === 'idle')).toBe(true)
  })
})

describe('execLine', () => {
  const all = (status: StepStatus) => Array.from({ length: 13 }, (_, i) => step(i + 1, status))

  it('says so when there is no run', () => {
    expect(execLine(all('idle'), false)).toEqual({ tone: 'idle', text: 'No run yet for this day' })
  })

  it('puts a failure first, then a running step, then a wait', () => {
    const steps = all('done')
    steps[9] = step(10, 'failed', 'Cite check')
    steps[11] = step(12, 'waiting')
    expect(execLine(steps, true)).toMatchObject({ tone: 'fail', text: 'Stopped at cite check' })
    steps[9] = step(10, 'done')
    steps[10] = step(11, 'active', 'Draft escalations')
    expect(execLine(steps, true)).toMatchObject({ tone: 'run' })
    steps[10] = step(11, 'done')
    expect(execLine(steps, true)).toEqual({ tone: 'wait', text: 'Step 12 is waiting for a person to decide' })
  })

  it('never calls a waiting step running', () => {
    const steps = all('done')
    steps[11] = step(12, 'waiting')
    expect(execLine(steps, true).tone).toBe('wait')
    expect(execLine(steps, true).text).not.toMatch(/running/i)
  })

  it('says the run is complete only when every step is done', () => {
    expect(execLine(all('done'), true).tone).toBe('done')
  })

  it('names the next step when the run rests between steps', () => {
    const steps = all('idle').map((s) => (s.n <= 6 ? { ...s, status: 'done' as const } : s))
    expect(execLine(steps, true).text).toContain('Steps 1 to 6 are done')
  })
})

describe('fillScenario', () => {
  it('puts the day into a command', () => {
    expect(fillScenario('python3 -m premarket run <scenario> --until 2', 'practice')).toBe('python3 -m premarket run practice --until 2')
  })
})
