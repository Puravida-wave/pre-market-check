import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MORNING } from '../../test/logRows'
import { refusal } from '../../test/refusal'
import { LATE_MS, tick } from '../../test/time'
import { aHistory, aHistoryNotBegun, aHistoryNotOpened, aHistoryOf, pageAsked, ROWS_A_PAGE } from './test/answers'
import { COUNTS, kept, LATEST, NEXT, rowsOf, SENTENCE, tableAt } from './test/historyPage'
import { main, showing } from './test/logsPage'

describe('Logs: the history, under the table of the day', () => {
  it("says the server's sentence first, and stands under the log", async () => {
    await showing(MORNING)
    const sentence = await kept().findByText(SENTENCE)
    const log = main().getByRole('region', { name: 'The log' })
    expect(log.compareDocumentPosition(sentence) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('says how many rows each table holds, in words and not by its key, and a table with no row at 0', async () => {
    await showing(MORNING)
    await kept().findByText(SENTENCE)
    const counts = rowsOf(tableAt(COUNTS)).map((row) => [within(row).getByRole('rowheader').textContent, within(row).getByRole('cell').textContent])
    expect(counts).toHaveLength(12)
    expect(counts[0]).toEqual(['read receipts', '20'])
    expect(counts).toContainEqual(['feedback cases', '0'])
    expect(kept().queryByText(/read_receipts|feedback_cases/)).toBeNull()
  })

  it("draws the latest rows newest first, each with its row number, when, which table and the server's line", async () => {
    await showing(MORNING)
    await kept().findByText(SENTENCE)
    expect(within(tableAt(LATEST)).getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Row', 'When', 'Table', 'What it records'])
    expect(rowsOf(tableAt(LATEST))).toHaveLength(ROWS_A_PAGE)
    const [first] = rowsOf(tableAt(LATEST))
    if (first === undefined) throw new Error('The latest rows are drawn.')
    expect([...within(first).getAllByRole('rowheader'), ...within(first).getAllByRole('cell')].map((cell) => cell.textContent))
      .toEqual(['60', '2026-11-04 07:00:00Z', 'read receipts', 'receipt of feedback/notes/practice.json, 2 notes'])
  })
})

describe('Logs: a history that is not intact, not there, or not answered', () => {
  it("says a history that is not intact as an alert, in the server's own sentence", async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistory({ intact: false, sentence: 'Row 31 does not follow row 30.' }) } } })
    expect((await kept().findByRole('alert')).textContent).toBe('Row 31 does not follow row 30.')
  })

  it("says what could not be read, and the server's reason, when the history cannot be opened, and draws no table and no row", async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistoryNotOpened('The history file is locked.') } } })
    expect(await kept().findByText('history: The history file is locked.')).toBeTruthy()
    expect(kept().getByText('The tables could not be read, so their rows are not counted.')).toBeTruthy()
    expect(kept().getByText('The latest rows could not be read.')).toBeTruthy()
    expect([kept().queryByRole('table'), kept().queryByRole('alert'), kept().queryByRole('button')]).toEqual([null, null, null])
  })

  it("says the server's sentence when there is no history yet, with every table at 0, and says that no row is held", async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistoryNotBegun() } } })
    expect(await kept().findByText('There is no history yet.')).toBeTruthy()
    expect(kept().getByText('The history holds no row yet.')).toBeTruthy()
    expect(rowsOf(tableAt(COUNTS)).map((one) => within(one).getByRole('cell').textContent)).toEqual(Array(12).fill('0'))
  })

  it("says that it could not be read, in the server's words, when the server refuses, and leaves the log as it is", async () => {
    await showing(MORNING, { answers: { 'GET /api/history': refusal(404, 'The history is not built yet.') } })
    expect(await kept().findByText(/^The history could not be read: /)).toBeTruthy()
    expect(kept().getByText(/The history is not built yet\./)).toBeTruthy()
    expect(main().getByRole('region', { name: 'The log' })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Logs did not load' })).toBeNull()
  })
})

describe('Logs: a history whose answer comes late', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('asks for the second page once when Next 25 is pressed twice before it is answered', async () => {
    const slow = ({ url }: { url: string }) => ({ json: aHistoryOf(60, pageAsked(url)), delayMs: pageAsked(url) === 1 ? undefined : LATE_MS })
    const page = await showing(MORNING, { answers: { 'GET /api/history': slow } })
    await kept().findByText('History intact: 60 rows.')
    fireEvent.click(kept().getByRole('button', NEXT))
    fireEvent.click(kept().getByRole('button', NEXT))
    expect(kept().queryByText('Page 2 of 3.')).toBeNull()
    await tick(LATE_MS)
    await kept().findByText('Page 2 of 3.')
    expect(page.server.asked().filter((asked) => asked.includes('page=3'))).toEqual([])
    expect(page.server.asked().filter((asked) => asked.includes('page=2'))).toHaveLength(1)
  })

  it('says that the history is being read until the server answers', async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistory(), delayMs: LATE_MS } } })
    expect(kept().getByText('Reading the history.')).toBeTruthy()
    expect(kept().queryByText(SENTENCE)).toBeNull()
    await tick(LATE_MS)
    expect(await kept().findByText(SENTENCE)).toBeTruthy()
    expect(kept().queryByText('Reading the history.')).toBeNull()
  })
})
