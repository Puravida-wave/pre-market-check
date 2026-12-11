import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../../api/polling'
import { aLive, aRunning, printedLines } from '../../../test/live'
import { refusal } from '../../../test/refusal'
import { LATE_MS, tick } from '../../../test/time'
import { log, openLive, waitForLog } from './test/livePage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

describe('the live log while it is read, and when there is nothing in it', () => {
  it('says that the logs are being read, with grey lines in the place of the words, until they come', async () => {
    openLive({ answers: { 'GET /api/live': { json: aLive(), delayMs: LATE_MS } } })
    expect(await screen.findByText('Reading the logs.')).toBeTruthy()
    expect(screen.getByText('Reading the logs.').parentElement?.querySelectorAll('[data-placeholder="line"]').length).toBeGreaterThan(0)
    expect(screen.queryByRole('log')).toBeNull()
    await tick(LATE_MS)
    await waitForLog()
    expect(screen.queryByText('Reading the logs.')).toBeNull()
  })

  it('says it is waiting for the first line when a process runs and has printed nothing', async () => {
    openLive({ live: aLive({ running: [aRunning()], lines: [] }) })
    await waitForLog()
    expect(log().getByText('Waiting for the first line…')).toBeTruthy()
  })

  it('says the day has no line yet when nothing runs and nothing was said', async () => {
    openLive({ live: aLive({ running: [], lines: [] }) })
    await waitForLog()
    expect(log().getByText('The day has no line in its log yet.')).toBeTruthy()
    expect(log().queryByText('Waiting for the first line…')).toBeNull()
  })

  it('stops saying it waits when the first line comes', async () => {
    const answers = [aLive({ running: [aRunning()], lines: [] }), aLive({ running: [aRunning()], lines: printedLines(1, 1) })]
    openLive({ live: () => answers.shift() ?? aLive({ running: [aRunning()] }) })
    await waitForLog()
    expect(log().getByText('Waiting for the first line…')).toBeTruthy()
    await tick(PROCESS_FOLLOW_MS)
    expect(log().queryByText('Waiting for the first line…')).toBeNull()
    expect(log().getByText('Printed line 1.')).toBeTruthy()
  })
})

describe('the live log when the server cannot give it', () => {
  it('says the server\'s own sentence when the log cannot be read, and draws no lines', async () => {
    openLive({ answers: { 'GET /api/live': refusal(409, 'The desk log could not be read.') } })
    expect(await screen.findByText(/The logs could not be read: The desk log could not be read\./)).toBeTruthy()
    expect(screen.queryByRole('log')).toBeNull()
  })

  it('keeps the lines it has when a later read fails, and says that what is shown is from the last reading', async () => {
    const answers = [{ json: aLive({ running: [aRunning()], lines: printedLines(1, 2) }) }, refusal(409, 'The desk log could not be read.')]
    openLive({ answers: { 'GET /api/live': () => answers.shift() ?? refusal(409, 'The desk log could not be read.') } })
    await waitForLog()
    await tick(PROCESS_FOLLOW_MS)
    expect(await screen.findByText(/What you see is from the last reading\./)).toBeTruthy()
    expect(log().getAllByText(/^Printed line/)).toHaveLength(2)
  })

  it('says what the server could not read of the log, in its own sentence with the part named, above the lines it could read', async () => {
    const problems = [{ part: 'guard', sentence: '2 lines of the guard log could not be read and were left out.' }]
    openLive({ live: aLive({ lines: printedLines(1, 2), problems }) })
    expect(await screen.findByText('guard: 2 lines of the guard log could not be read and were left out.')).toBeTruthy()
    expect(log().getAllByText(/^Printed line/)).toHaveLength(2)
  })
})
