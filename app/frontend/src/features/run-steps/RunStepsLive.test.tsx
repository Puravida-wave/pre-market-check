import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOLLOW_MS, PROCESS_FOLLOW_MS, PROCESS_IDLE_MS } from '../../api/polling'
import { anAgents, anAgentsAtWork } from '../../test/agents'
import { aProcess, aProcessList, aRunningProcess, checksSteps } from '../../test/processes'
import { aStep, aWholePipeline, wholeSteps } from '../../test/runSteps'
import { tick } from '../../test/time'
import { drawer, framed, stepLine } from './test/panelPage'

// "Why there's no updates in the Run steps panel": a run in progress moves the steps without a reload. While the checks run, steps 1 to 6 stand as the
// running process says them and the top line is its sentence; when it ends the pipeline's record takes over. While the agents run, the lead and the
// helpers show where they stand and their calls so far. The panel reads the pipeline only while a process of the day runs.
const PIPELINE = 'GET /api/pipeline'
const serving = { processes: aProcessList(), pipeline: aWholePipeline(), agents: anAgents() }
const answers = {
  'GET /api/processes': () => ({ json: serving.processes }),
  [PIPELINE]: () => ({ json: serving.pipeline }),
  'GET /api/agents': () => ({ json: serving.agents }),
}
const asked = (page: ReturnType<typeof framed>, request: string) => page.server.asked().filter((one) => one === request).length

/** The pipeline before the checks: steps 1 to 6 not reached, as the record has them while the checks run. */
const beforeTheChecks = () => aWholePipeline({
  steps: wholeSteps().map((step) => (step.n <= 6 ? aStep({ ...step, status: 'idle', summary: '' }) : step)),
  where: 'Step 1 of 16 has not run.',
})
const open = async () => {
  const page = framed(answers)
  fireEvent.click(screen.getByRole('button', { name: 'Run steps' }))
  await screen.findByRole('dialog', { name: 'Run steps' })
  await drawer().findByRole('button', { name: 'Start' })
  return page
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  serving.processes = aProcessList()
  serving.pipeline = aWholePipeline()
  serving.agents = anAgents()
  window.history.replaceState(null, '', '/')
})
afterEach(() => vi.useRealTimers())

describe('Run steps: while the checks run', () => {
  const running = (done: number) => {
    const steps = checksSteps(done)
    return aProcessList([aRunningProcess({ steps, sentence: `Step ${done + 1} of 6 is running: ${steps[done]?.name}.` })])
  }

  it('says the process\'s own sentence at the top, and each of steps 1 to 6 as the process says it, with its line', async () => {
    serving.pipeline = beforeTheChecks()
    serving.processes = running(2)
    await open()
    expect(await drawer().findByText('Step 3 of 6 is running: Check the clocks.')).toBeTruthy()
    expect(stepLine('Start').textContent).toContain('Done · Read the data: 1 of 6 read.')
    expect(stepLine('Market clocks').textContent).toContain('Done · Read the context: 2 of 6 read.')
    expect(stepLine('Read the data').textContent).toContain('Running')
    expect(stepLine('Run the checks').textContent).toContain('Waiting')
    expect(stepLine('Lead agent').textContent).toContain('Done · The agent wrote findings.json.')
  })

  it('marks the running step with the running mark, a word beside it, and no other step', async () => {
    serving.pipeline = beforeTheChecks()
    serving.processes = running(2)
    await open()
    await drawer().findByText('Step 3 of 6 is running: Check the clocks.')
    expect(stepLine('Read the data').querySelector('.spinner')).not.toBeNull()
    expect(stepLine('Read the data').querySelector('.dx-rs-stands')?.textContent).toContain('Running')
    expect(stepLine('Start').querySelector('.spinner')).toBeNull()
    expect(drawer().getAllByText('Running')).toHaveLength(1)
  })

  it('moves a step from waiting to running to done as the server says so, without a reload', async () => {
    serving.pipeline = beforeTheChecks()
    serving.processes = running(2)
    await open()
    await drawer().findByText('Step 3 of 6 is running: Check the clocks.')
    expect(stepLine('Run the checks').textContent).toContain('Waiting')
    serving.processes = running(3)
    await tick(PROCESS_FOLLOW_MS)
    expect(await drawer().findByText('Step 4 of 6 is running: Check the evidence.')).toBeTruthy()
    expect(stepLine('Read the data').textContent).toContain('Done')
    expect(stepLine('Run the checks').textContent).toContain('Running')
  })

  it('leaves the pipeline\'s record in charge when the checks have ended, and reads it once more, then no more', async () => {
    serving.pipeline = beforeTheChecks()
    serving.processes = running(5)
    const page = await open()
    await drawer().findByText('Step 6 of 6 is running: Write the record.')
    serving.pipeline = aWholePipeline()
    serving.processes = aProcessList([aProcess()])
    await tick(PROCESS_FOLLOW_MS)
    expect(await drawer().findByText(/Step 13 of 16 waits for a person\./)).toBeTruthy()
    expect(stepLine('Read the data').textContent).toContain('Done · 22 files, 105 rows, identifiers kept as text')
    const atTheEnd = asked(page, PIPELINE)
    await tick(FOLLOW_MS * 4)
    expect(asked(page, PIPELINE)).toBe(atTheEnd)
  })

  it('reads the pipeline every 2 seconds while they run', async () => {
    serving.pipeline = beforeTheChecks()
    serving.processes = running(2)
    const page = await open()
    const before = asked(page, PIPELINE)
    await tick(FOLLOW_MS * 3)
    expect(asked(page, PIPELINE)).toBeGreaterThanOrEqual(before + 2)
  })
})

describe('Run steps: while the agents run', () => {
  it('shows the lead and the four helpers working, with their calls so far, and reads them again', async () => {
    serving.agents = anAgentsAtWork(3)
    serving.pipeline = aWholePipeline({ steps: wholeSteps().map((step) => (step.key === 'chief' ? aStep({ ...step, status: 'active', summary: '' }) : step)) })
    serving.processes = aProcessList([aRunningProcess({ kind: 'agents', steps: null, sentence: 'The agents are working on practice.' })])
    await open()
    await eventuallySays(stepLine('Lead agent'), 'working')
    expect(stepLine('Lead agent').textContent).toContain('Working now')
    expect(stepLine('Lead agent').querySelectorAll('.spinner')).toHaveLength(2)
    serving.agents = anAgentsAtWork(9)
    await tick(FOLLOW_MS)
    expect(await eventuallySays(stepLine('Lead agent'), 'Calls 9')).toBeTruthy()
  })
})

describe('Run steps: with nothing running', () => {
  it('reads the pipeline once, and not again however long the panel stays open', async () => {
    const page = await open()
    await tick(PROCESS_IDLE_MS * 3)
    expect(asked(page, PIPELINE)).toBe(1)
  })
})

/** The text of a line of the panel once it says this: a reading that has not come yet is waited for. */
const eventuallySays = (line: HTMLElement, text: string) => vi.waitFor(() => {
  const found = line.textContent ?? ''
  if (!found.includes(text)) throw new Error(`The line does not yet say ${text}: ${found}`)
  return found
})
