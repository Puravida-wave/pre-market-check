import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { answer } from '../../test/screen'
import { LATE_MS, tick } from '../../test/time'
import { aBoard, ANSWER, anOverview, NO_RUN } from './test/answers'
import { board, drawn } from './test/boardPage'

describe('Today: a day with no run, and a board that could not be read', () => {
  it('says in the server\'s sentence that there is no run, and offers the one main button to run the checks', async () => {
    board(anOverview(), { 'GET /api/board': NO_RUN })
    await screen.findByText(NO_RUN.json.error.message)
    expect(answer()).toBe(NO_RUN.json.error.message)
    expect(screen.getByRole('button', { name: 'Run the checks' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Markets' })).toBeNull()
  })

  it('says which reading failed, in the server\'s sentence, keeps the title, and reads again on request', async () => {
    const refusal = { status: 409, json: { error: { code: 'unreadable', message: 'The checks\' files could not be read.' } } }
    const state = { failing: true }
    board(anOverview(), { 'GET /api/board': () => (state.failing ? refusal : { json: aBoard() }) })
    expect(await screen.findByText('The checks\' files could not be read.')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 1, name: 'Today' })).toBeTruthy()
    state.failing = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await drawn()
    expect(answer()).toBe(ANSWER)
  })

  it('says the overview could not be read, in the server\'s sentence, where the markets would be, and keeps the sentence and the line over it', async () => {
    const refusal = { status: 409, json: { error: { code: 'unreadable', message: 'The overview could not be made.' } } }
    board(anOverview(), { 'GET /api/overview': refusal })
    await drawn()
    expect(await screen.findByText(/The overview could not be made\./)).toBeTruthy()
    expect(answer()).toBe(ANSWER)
    expect(screen.queryByRole('region', { name: 'Markets' })).toBeNull()
  })

  it('says the overview has no run, in the server\'s sentence, where the markets would be', async () => {
    board(anOverview(), { 'GET /api/overview': NO_RUN })
    await drawn()
    expect(await screen.findByText(NO_RUN.json.error.message)).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Markets' })).toBeNull()
  })
})

describe('Today: the day while the server has not yet answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is reading the board while it reads, under the title', async () => {
    board(anOverview(), { 'GET /api/board': { json: aBoard(), delayMs: LATE_MS } })
    expect(await screen.findByText('Reading The board.')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 1, name: 'Today' })).toBeTruthy()
    expect(document.querySelector('[data-first-answer]')).toBeNull()
    await tick(LATE_MS)
    await drawn()
  })

  it('says it is reading the markets and the clock while the overview comes, with the sentence and the line already there', async () => {
    board(anOverview(), { 'GET /api/overview': { json: anOverview(), delayMs: LATE_MS } })
    await drawn()
    expect(await screen.findByText('Reading the markets and the clock.')).toBeTruthy()
    expect(answer()).toBe(ANSWER)
    await tick(LATE_MS)
    expect(await screen.findByRole('region', { name: 'Markets' })).toBeTruthy()
  })
})

describe('Today: what the server could not read of a part no place on the screen shows', () => {
  it('says it above the markets, in the server\'s own sentence with the part named, for the board and for the overview', async () => {
    const lines = [{ part: 'decisions', sentence: 'feedback/board_decisions.json is not valid JSON.' }]
    const overview = anOverview({ problems: [{ part: 'waiting', sentence: 'The drafts could not be listed.' }] })
    board(overview, { 'GET /api/board': { json: aBoard({ problems: lines }) } })
    await drawn()
    const list = await screen.findByRole('list', { name: 'What could not be read' })
    expect(list.textContent).toBe('decisions: feedback/board_decisions.json is not valid JSON.waiting: The drafts could not be listed.')
    expect(await screen.findByRole('region', { name: 'Markets' })).toBeTruthy()
  })

  it('says nothing above the markets for a part it says in its own place, and has no such list when nothing could not be read', async () => {
    board(anOverview({ clock: null, problems: [{ part: 'clock', sentence: 'The clocks could not be read.' }] }))
    await drawn()
    expect(await screen.findByRole('group', { name: 'clock could not be read' })).toBeTruthy()
    expect(screen.queryByRole('list', { name: 'What could not be read' })).toBeNull()
  })
})
