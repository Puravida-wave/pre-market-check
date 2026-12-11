import { renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pageOver } from '../test/page'
import { aProcess, aProcessList, aRunningProcess, checksSteps } from '../test/processes'
import { aRunPipeline, aStep, PHASES, someSteps } from '../test/runSteps'
import { tick } from '../test/time'
import { usePipeline } from './pipeline'
import { FOLLOW_MS, PROCESS_IDLE_MS } from './polling'

// "Why there's no updates in the Run steps panel": the pipeline was read once and never again. A run in progress moves it: while a process of the day
// runs, the pipeline is read every 2 seconds, and once more when the process has ended; an idle desk reads it once.
beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  window.history.replaceState(null, '', '/')
})
afterEach(() => vi.useRealTimers())

const asked = (page: ReturnType<typeof pageOver>, request: string) => page.server.asked().filter((one) => one === request).length
const PIPELINE = 'GET /api/pipeline'

/** What the server answers now: a test changes it as the run goes on. */
const serving = { processes: aProcessList(), pipeline: aRunPipeline() }
const server = () => pageOver({ 'GET /api/processes': () => ({ json: serving.processes }), [PIPELINE]: () => ({ json: serving.pipeline }) })

/** The pipeline with one step in this state. */
const withStep = (status: 'idle' | 'active' | 'done') => aRunPipeline({
  steps: someSteps().map((step) => (step.key === 'context' ? aStep({ ...step, status }) : step)),
  blocks: PHASES,
})

describe('the pipeline, while a process of the day runs', () => {
  beforeEach(() => {
    serving.processes = aProcessList()
    serving.pipeline = aRunPipeline()
  })

  it('is read once for an idle desk, and not again however long it stays', async () => {
    const page = server()
    renderHook(() => usePipeline(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, PIPELINE)).toBe(1))
    await tick(PROCESS_IDLE_MS * 3)
    expect(asked(page, PIPELINE)).toBe(1)
  })

  it('is not read again for a process that is done', async () => {
    serving.processes = aProcessList([aProcess()])
    const page = server()
    renderHook(() => usePipeline(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, PIPELINE)).toBe(1))
    await tick(FOLLOW_MS * 4)
    expect(asked(page, PIPELINE)).toBe(1)
  })

  it('is read every 2 seconds while a process of the day runs, and shows what the server now says: a step moves from waiting to running to done', async () => {
    serving.processes = aProcessList([aRunningProcess({ steps: checksSteps(1) })])
    serving.pipeline = withStep('idle')
    const page = server()
    const { result } = renderHook(() => usePipeline(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.steps.find((step) => step.key === 'context')?.status).toBe('idle'))
    serving.pipeline = withStep('active')
    await tick(FOLLOW_MS)
    expect(result.current.data?.steps.find((step) => step.key === 'context')?.status).toBe('active')
    serving.pipeline = withStep('done')
    await tick(FOLLOW_MS)
    expect(result.current.data?.steps.find((step) => step.key === 'context')?.status).toBe('done')
  })

  it('starts no second reading while the last is not answered, and reads nothing for a process of no day (the scheduler, the Terminal)', async () => {
    serving.processes = aProcessList([aRunningProcess({ kind: 'scheduler', day: null, steps: null })])
    const page = server()
    renderHook(() => usePipeline(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, PIPELINE)).toBe(1))
    await tick(FOLLOW_MS * 4)
    expect(asked(page, PIPELINE)).toBe(1)
  })

  it('reads the pipeline once more when the process ends, and then no more', async () => {
    serving.processes = aProcessList([aRunningProcess()])
    const page = server()
    renderHook(() => usePipeline(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, PIPELINE)).toBe(1))
    await tick(FOLLOW_MS)
    const whileRunning = asked(page, PIPELINE)
    expect(whileRunning).toBeGreaterThan(1)
    serving.pipeline = withStep('done')
    serving.processes = aProcessList([aProcess()])
    await tick(1000)
    const atTheEnd = asked(page, PIPELINE)
    expect(atTheEnd).toBeGreaterThan(whileRunning)
    await tick(FOLLOW_MS * 4)
    expect(asked(page, PIPELINE)).toBe(atTheEnd)
  })
})
