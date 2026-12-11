import { describe, expect, it } from 'vitest'
import type { RunStep, StepStatus, Workflow, WorkflowStep } from '../api/types'
import { execLine, normaliseSteps, fillScenario } from './steps'

const definition = (n: number, key: string, block = 1): WorkflowStep => ({ n, key, block, name: `Step ${n}`, who: 'code', plain: '', command: '', writes: '', dies_without: '', production: '' })

const workflow: Workflow = {
  blocks: [],
  steps: Array.from({ length: 16 }, (_, i) => definition(i + 1, `k${i + 1}`)),
}

const step = (n: number, status: StepStatus, name = `Step ${n}`): RunStep => ({ n, key: `k${n}`, name, who: 'code', status, summary: '' })
const statusOf = (steps: RunStep[], n: number) => steps.find((s) => s.n === n)?.status

describe('normaliseSteps', () => {
  it('always returns the 16 steps and calls a step the server did not report idle', () => {
    const steps = normaliseSteps(workflow, [step(1, 'done'), step(4, 'active')])
    expect(steps).toHaveLength(16)
    expect(statusOf(steps, 1)).toBe('done')
    expect(statusOf(steps, 4)).toBe('active')
    expect(statusOf(steps, 16)).toBe('idle')
  })

  it('returns every step the workflow has, so a workflow of another length gives another length', () => {
    const short: Workflow = { blocks: [], steps: workflow.steps.slice(0, 3) }
    expect(normaliseSteps(short, [step(2, 'done')]).map((s) => s.n)).toEqual([1, 2, 3])
  })

  it('treats an unknown status as idle instead of passing it on', () => {
    const steps = normaliseSteps(workflow, [{ ...step(2, 'done'), status: 'finished' as StepStatus }])
    expect(statusOf(steps, 2)).toBe('idle')
  })

  describe('the recheck', () => {
    const real: Workflow = { blocks: [], steps: [definition(13, 'approval', 3), definition(14, 'hold_or_trade', 3), definition(15, 'recheck', 3)] }
    const reported = (approval: StepStatus, hold: StepStatus, recheck: StepStatus): RunStep[] => [
      { ...step(13, approval), key: 'approval' }, { ...step(14, hold), key: 'hold_or_trade' }, { ...step(15, recheck), key: 'recheck' },
    ]

    it('is not started until the words are approved, whatever the server says', () => {
      expect(statusOf(normaliseSteps(real, reported('waiting', 'idle', 'done')), 15)).toBe('idle')
      expect(statusOf(normaliseSteps(real, reported('idle', 'idle', 'active')), 15)).toBe('idle')
      expect(statusOf(normaliseSteps(real, reported('done', 'idle', 'done')), 15)).toBe('done')
      expect(statusOf(normaliseSteps(real, reported('done', 'idle', 'active')), 15)).toBe('active')
    })

    it('follows the approval only: a hold or trade decision neither starts it nor holds it back', () => {
      expect(statusOf(normaliseSteps(real, reported('waiting', 'done', 'done')), 15)).toBe('idle')
      expect(statusOf(normaliseSteps(real, reported('done', 'waiting', 'done')), 15)).toBe('done')
      expect(statusOf(normaliseSteps(real, reported('done', 'idle', 'active')), 15)).toBe('active')
    })

    it('leaves the hold or trade step as the server reports it', () => {
      expect(statusOf(normaliseSteps(real, reported('waiting', 'waiting', 'idle')), 14)).toBe('waiting')
      expect(statusOf(normaliseSteps(real, reported('idle', 'done', 'idle')), 14)).toBe('done')
    })
  })

  it('carries what a step checked about itself, when the server sends it', () => {
    const steps = normaliseSteps(workflow, [{ ...step(3, 'done'), validation: { check: 'columns and row counts', ok: true, detail: '22 files' } }, step(4, 'done')])
    expect(steps.find((s) => s.n === 3)!.validation).toEqual({ check: 'columns and row counts', ok: true, detail: '22 files' })
    expect(steps.find((s) => s.n === 4)!.validation).toBeUndefined()
  })

  it('works before the workflow has loaded and when there is no run', () => {
    expect(normaliseSteps(null, null)).toHaveLength(16)
    expect(normaliseSteps(null, null).map((s) => s.n)).toEqual(Array.from({ length: 16 }, (_, i) => i + 1))
    expect(normaliseSteps(workflow, undefined).every((s) => s.status === 'idle')).toBe(true)
  })
})

describe('execLine', () => {
  const all = (status: StepStatus) => Array.from({ length: 16 }, (_, i) => step(i + 1, status))

  it('says so when there is no run', () => {
    expect(execLine(all('idle'), false)).toEqual({ tone: 'idle', text: 'No run yet for this day' })
  })

  it('puts a failure first, then a running step, then a wait', () => {
    const steps = all('done')
    steps[10] = step(11, 'failed', 'Number check')
    steps[13] = step(14, 'waiting')
    expect(execLine(steps, true)).toMatchObject({ tone: 'fail', text: 'Stopped at number check' })
    steps[10] = step(11, 'done')
    steps[9] = step(10, 'active', 'Draft the message')
    expect(execLine(steps, true)).toEqual({ tone: 'run', text: 'Running step 10, draft the message' })
    steps[9] = step(10, 'done')
    expect(execLine(steps, true)).toEqual({ tone: 'wait', text: 'Step 14 is waiting for a person to decide' })
  })

  it('never calls a waiting step running', () => {
    const steps = all('done')
    steps[12] = step(13, 'waiting')
    expect(execLine(steps, true).tone).toBe('wait')
    expect(execLine(steps, true).text).not.toMatch(/running/i)
  })

  it('says the run is complete only when every step is done, the last one included', () => {
    expect(execLine(all('done'), true).tone).toBe('done')
    const steps = all('done')
    steps[15] = step(16, 'idle')
    expect(execLine(steps, true)).toEqual({ tone: 'idle', text: 'Steps 1 to 15 are done. Next is step 16, step 16' })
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
