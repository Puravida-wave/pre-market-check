import { fireEvent, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { pressNext } from '../../rules/simple.pages'
import { MORNING } from '../../test/logRows'
import { aHistory, aHistoryOf, pageAsked, rowsOnPage } from './test/answers'
import { kept, LATEST, NEXT, rowsOf, SENTENCE, tableAt } from './test/historyPage'
import { main, showing } from './test/logsPage'

describe('Logs: the history in pages of 25, read from the server a page at a time', () => {
  /** A server that has a page of a history of `rows` rows for each page it is asked for. */
  const pagedAnswers = (rows: number) => ({
    'GET /api/history': ({ url }: { url: string }) => ({ json: aHistoryOf(rows, pageAsked(url)) }),
  })

  it('reads the next page from the server when Next 25 is pressed, and the first again from First 25', async () => {
    const page = await showing(MORNING, { answers: pagedAnswers(60), search: '?day=practice' })
    await kept().findByText('History intact: 60 rows.')
    expect(kept().queryByRole('button', { name: 'First 25' })).toBeNull()
    fireEvent.click(kept().getByRole('button', NEXT))
    await kept().findByText('Page 2 of 3.')
    expect(page.server.asked()).toContain('GET /api/history?day=practice&page=2')
    const [first] = rowsOf(tableAt(LATEST))
    if (first === undefined) throw new Error('The second page has rows.')
    expect(within(first).getByRole('rowheader').textContent).toBe('35')
    fireEvent.click(kept().getByRole('button', NEXT))
    await kept().findByText('Page 3 of 3.')
    expect(rowsOf(tableAt(LATEST))).toHaveLength(10)
    expect(kept().queryByRole('button', NEXT)).toBeNull()
    fireEvent.click(kept().getByRole('button', { name: 'First 25' }))
    await kept().findByText('Page 1 of 3.')
    expect(kept().queryByRole('button', { name: 'First 25' })).toBeNull()
  })

  it('says the page above the rows, so that the buttons that turn the pages stand right under the rows they turn', async () => {
    await showing(MORNING, { answers: pagedAnswers(60) })
    const next = await kept().findByRole('button', NEXT)
    expect(next.parentElement?.previousElementSibling?.tagName).toMatch(/^(?:TABLE|DIALOG)$/)
    expect(tableAt(LATEST).previousElementSibling?.textContent).toBe('Page 1 of 3.')
  })

  it('is counted by the limits as every table is: Next 25 follows 25 rows and shows the next 25, though the server turns the page', async () => {
    await showing(MORNING, { answers: pagedAnswers(80) })
    await kept().findByText('History intact: 80 rows.')
    const [measured] = await pressNext(main().getByRole('region', { name: 'History' }))
    expect(measured).toEqual({ claimed: 25, table: true, before: 25, after: 25, moved: true })
  })

  it('offers no Next 25 for a history of exactly one page of rows: a page the server says is not there is not offered', async () => {
    await showing(MORNING, { answers: pagedAnswers(25) })
    await kept().findByText('History intact: 25 rows.')
    expect(rowsOf(tableAt(LATEST))).toHaveLength(25)
    expect(kept().queryByRole('button', NEXT)).toBeNull()
    expect(kept().queryByRole('button', { name: 'First 25' })).toBeNull()
  })

  it('offers Next 25 after the first of exactly 50 rows, and no Next 25 on the second: the third page does not exist', async () => {
    await showing(MORNING, { answers: pagedAnswers(50) })
    await kept().findByText('History intact: 50 rows.')
    fireEvent.click(kept().getByRole('button', NEXT))
    await kept().findByText('Page 2 of 2.')
    expect(rowsOf(tableAt(LATEST))).toHaveLength(25)
    expect(kept().queryByRole('button', NEXT)).toBeNull()
  })

  it('offers no Next 25 over a page that holds no row, even when the server counts a page after it, and still leads back to the first', async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistory({ latest: [], page: 2, pages: 3 }) } } })
    await kept().findByText('The history holds no row on this page.')
    expect(kept().queryByRole('button', NEXT)).toBeNull()
    expect(kept().getByRole('button', { name: 'First 25' })).toBeTruthy()
  })

  it('draws the rows the server gave for a page, and counts none of them itself', async () => {
    await showing(MORNING, { answers: { 'GET /api/history': { json: aHistory({ latest: rowsOnPage(1).slice(0, 3) }) } } })
    await kept().findByText(SENTENCE)
    expect(rowsOf(tableAt(LATEST))).toHaveLength(3)
  })
})
