import { focusManager } from '@tanstack/react-query'
import { fireEvent, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOLLOW_MS } from '../../api/polling'
import { aLogs, aRow, MORNING } from '../../test/logRows'
import { aRunPipeline, someSteps, stepsWithAgentsAtWork } from '../../test/runSteps'
import { goTo } from '../../test/open'
import { watchTheFollow } from '../../test/follow'
import { tick } from '../../test/time'
import { log, main, panel, pick, sentences, showing } from './test/logsPage'

const FOLLOWING = 'Following the run: this log is read again every 2 seconds until the run ends.'
const READ = 'Read alerts_check.csv as of 07:45.'
const LOGS_ASKED = 'GET /api/logs?order=newest'
const NEW_ROW = aRow({ n: 99, at: '2026-11-04T07:59:00Z', text: 'Wrote the finding for ENG-003.', source: 'agents', kind: 'ai', group: 'ai', who: 'agents' })

const times = (page: Awaited<ReturnType<typeof showing>>, request: string) => page.server.asked().filter((asked) => asked === request).length

/** What the server answers now: a test changes it as the run goes on. */
const serving = { timeline: MORNING, steps: stepsWithAgentsAtWork() }
const working = {
  'GET /api/logs': () => ({ json: aLogs({ timeline: serving.timeline }) }),
  'GET /api/pipeline': () => ({ json: aRunPipeline({ steps: serving.steps }) }),
}

describe('Logs: following a run of the agents', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.timeline = MORNING
    serving.steps = stepsWithAgentsAtWork()
  })
  afterEach(() => {
    focusManager.setFocused(undefined)
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('says in one line that it follows the run while the agents work, and reads the log again every 2 seconds', async () => {
    const page = await showing(MORNING, { answers: working })
    expect(await main().findByText(FOLLOWING)).toBeTruthy()
    const before = times(page, LOGS_ASKED)
    await tick(FOLLOW_MS - 500)
    expect(times(page, LOGS_ASKED)).toBe(before)
    await tick(1000)
    expect(times(page, LOGS_ASKED)).toBe(before + 1)
    await tick(FOLLOW_MS)
    expect(times(page, LOGS_ASKED)).toBe(before + 2)
  })

  it('reads the log and the pipeline together, by the one timer of the page', async () => {
    const running = watchTheFollow()
    const page = await showing(MORNING, { answers: working })
    await main().findByText(FOLLOWING)
    const before = [times(page, LOGS_ASKED), times(page, 'GET /api/pipeline')]
    await tick(FOLLOW_MS + 500)
    expect([times(page, LOGS_ASKED), times(page, 'GET /api/pipeline')]).toEqual(before.map((count) => count + 1))
    expect(running()).toBe(1)
  })

  it('shows a row that came in between, and keeps the row a person selected selected, with its panel', async () => {
    await showing(MORNING, { answers: working })
    await main().findByText(FOLLOWING)
    pick(READ)
    serving.timeline = [...MORNING, NEW_ROW]
    await tick(FOLLOW_MS + 500)
    expect(await main().findByText(NEW_ROW.text)).toBeTruthy()
    expect(sentences()).toEqual([...MORNING, NEW_ROW].map((one) => one.text))
    expect(panel().getByRole('heading', { level: 2, name: READ })).toBeTruthy()
    expect(main().getByRole('button', { name: READ, pressed: true })).toBeTruthy()
  })

  it('does not follow, and does not read again, when no run is on', async () => {
    const running = watchTheFollow()
    const page = await showing(MORNING)
    expect(main().queryByText(FOLLOWING)).toBeNull()
    const before = times(page, LOGS_ASKED)
    await tick(FOLLOW_MS * 4)
    expect(times(page, LOGS_ASKED)).toBe(before)
    expect(running()).toBe(0)
  })

  it('stops following when the run ends: the line goes, the log is read once more, and no timer is left', async () => {
    const running = watchTheFollow()
    const page = await showing(MORNING, { answers: working })
    await main().findByText(FOLLOWING)
    expect(running()).toBe(1)
    serving.steps = someSteps()
    serving.timeline = [...MORNING, NEW_ROW]
    await tick(FOLLOW_MS + 500)
    await waitFor(() => expect(main().queryByText(FOLLOWING)).toBeNull())
    expect(await main().findByText(NEW_ROW.text)).toBeTruthy()
    expect(running()).toBe(0)
    const settled = times(page, LOGS_ASKED)
    await tick(FOLLOW_MS * 4)
    expect(times(page, LOGS_ASKED)).toBe(settled)
  })

  it('stops reading when the screen is left, and leaves no timer running', async () => {
    const running = watchTheFollow()
    const page = await showing(MORNING, { answers: working })
    await main().findByText(FOLLOWING)
    expect(running()).toBe(1)
    await goTo('#/sources')
    // The next screen is a chunk that is fetched first: the log stays until it is drawn, and its timer goes with it.
    await waitFor(() => expect(running()).toBe(0))
    expect(main().queryByRole('region', { name: 'The log' })).toBeNull()
    const before = [times(page, LOGS_ASKED), times(page, 'GET /api/pipeline')]
    await tick(FOLLOW_MS * 4)
    expect([times(page, LOGS_ASKED), times(page, 'GET /api/pipeline')]).toEqual(before)
  })

  it('asks the server nothing while the tab is hidden', async () => {
    const page = await showing(MORNING, { answers: working })
    await main().findByText(FOLLOWING)
    const before = times(page, LOGS_ASKED)
    focusManager.setFocused(false)
    await tick(FOLLOW_MS * 4)
    expect(times(page, LOGS_ASKED)).toBe(before)
    focusManager.setFocused(true)
    await tick(FOLLOW_MS)
    expect(times(page, LOGS_ASKED)).toBeGreaterThan(before)
  })
})

describe('Logs: a screen that follows keeps what a person did', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.steps = stepsWithAgentsAtWork()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('keeps the page of the table a person turned to, when the log is read again', async () => {
    const rows = Array.from({ length: 30 }, (_, at) => aRow({ n: at + 1, at: `2026-11-04T07:${String(at).padStart(2, '0')}:00Z`, text: `Row ${at + 1}.` }))
    serving.timeline = rows
    await showing(rows, { answers: working })
    await main().findByText(FOLLOWING)
    fireEvent.click(log().getByRole('button', { name: 'Next 25' }))
    serving.timeline = [...rows, aRow({ n: 31, at: '2026-11-04T07:31:00Z', text: 'Row 31.' })]
    await tick(FOLLOW_MS + 500)
    expect(await main().findByText('Row 31.')).toBeTruthy()
    expect(sentences()[0]).toBe('Row 26.')
  })
})
