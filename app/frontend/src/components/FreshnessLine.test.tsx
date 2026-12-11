import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { held } from '../test/held'
import { aMeta } from '../test/meta'
import { aMorning, aMorningWithNoRun } from '../test/morning'
import { pageOver } from '../test/page'
import { aProcess, aProcessList, aRunningProcess } from '../test/processes'
import { LATE_MS, tick } from '../test/time'
import { FreshnessLine } from './FreshnessLine'

/** The line over a fake server that answers what the page already reads: the desk, the morning and the processes. */
function line(answers: Parameters<typeof pageOver>[0] = {}) {
  const page = pageOver({
    'GET /api/meta': { json: aMeta() },
    'GET /api/morning': { json: aMorning() },
    'GET /api/processes': { json: aProcessList([aProcess()]) },
    ...answers,
  })
  render(<FreshnessLine />, { wrapper: page.wrapper })
  return page
}

/** The line that says exactly this: its words are spread over a bold part and plain text, so it is found by its whole text. */
const says = (text: string) => screen.findByText((_content, element) => element?.tagName === 'P' && element.textContent === text)

describe('how fresh the desk screens are, in one line', () => {
  it('says when the data is as of, when the checks were done and who started them, in the server\'s words', async () => {
    line()
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')).toBeTruthy()
  })

  it('says the data is as of each market\'s own time when the run was not judged at one time', async () => {
    const morning = aMorning()
    line({ 'GET /api/morning': { json: { ...morning, run: morning.run && { ...morning.run, at: null } } } })
    expect(await says('Data as of: each market at its own time · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')).toBeTruthy()
  })

  it('names who started the run from the newest checks of the processes that are done, not from one that is still running', async () => {
    line({ 'GET /api/processes': { json: aProcessList([aRunningProcess({ id: 'p3', by: 'Tom Baker' }), aProcess({ id: 'p2', by: 'Ben Okoye' })]) } })
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ben Okoye')).toBeTruthy()
  })

  it('says who started it is not recorded when the processes list no checks, and never names another process', async () => {
    line({ 'GET /api/processes': { json: aProcessList([aProcess({ kind: 'agents', by: 'Tom Baker' })]) } })
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: not recorded')).toBeTruthy()
  })

  it('says the saved run took no name when its process has none', async () => {
    line({ 'GET /api/processes': { json: aProcessList([aProcess({ kind: 'saved_run', by: null })]) } })
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: no name taken')).toBeTruthy()
  })

  it('says when the checks were done is not recorded when the run has no start, and never leaves a blank', async () => {
    const morning = aMorning()
    line({ 'GET /api/morning': { json: { ...morning, run: morning.run && { ...morning.run, started_at: null } } } })
    expect(await says('Data as of: 07:45 · Checks done: not recorded · Started by: Ana Ruiz')).toBeTruthy()
  })

  it('says the run is being read, then that the desk has no run for the day, in words, and never a blank', async () => {
    line({ 'GET /api/morning': { json: aMorningWithNoRun() } })
    expect(screen.getByText('Reading the run.')).toBeTruthy()
    expect(await screen.findByText('No run for this day yet.')).toBeTruthy()
  })

  it('says the run could not be read, in the server\'s sentence', async () => {
    line({ 'GET /api/morning': { status: 409, json: { error: { code: 'unreadable', message: 'The morning could not be made.' } } } })
    expect(await screen.findByText(/The run could not be read: The morning could not be made\./)).toBeTruthy()
  })
})

describe('how fresh the desk screens are, while the processes are read', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says who started it is being read, as a fact with its label, and then who it was', async () => {
    line({ 'GET /api/processes': { json: aProcessList([aProcess()]), delayMs: LATE_MS } })
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: being read')).toBeTruthy()
    await tick(LATE_MS)
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')).toBeTruthy()
  })
})

describe('how fresh the desk screens are: while it is read again', () => {
  it('says "Updating…" at the end of the line while the morning is read again in the background, keeps the old words, and drops it when read', async () => {
    const gate = held()
    let reads = 0
    const page = line({ 'GET /api/morning': () => ({ json: aMorning(), held: ++reads === 1 ? undefined : gate.until }) })
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')).toBeTruthy()
    void act(() => page.client.invalidateQueries())
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz · Updating…')).toBeTruthy()
    gate.release()
    expect(await says('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')).toBeTruthy()
  })
})

