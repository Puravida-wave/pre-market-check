import { fireEvent } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aRow, MORNING } from '../../test/logRows'
import { log, main, panelFields, pick, rowOf, sentences, showing } from './test/logsPage'

const answer = () => document.querySelector('[data-first-answer]')?.textContent ?? ''

/** Two dates in one log, as the practice day has them: lines of another run (3 Dec) before this morning's (4 Dec). */
const TWO_DATES = [
  aRow({ n: 1, at: '2026-12-03T15:57:12Z', text: 'Read borrow_check.csv for the run of the 3rd.' }),
  aRow({ n: 2, at: '2026-12-03T16:02:40Z', text: 'Ran the 18 checks for the run of the 3rd.' }),
  aRow({ n: 3, at: '2026-12-04T07:45:02Z', text: 'Read alerts_check.csv as of 07:45.' }),
]

const NUMBERED = (count: number) => Array.from({ length: count }, (_, at) => aRow({ n: at + 1, at: '2026-11-04T07:45:02Z', text: `Row ${at + 1}.` }))

describe('Logs: says what it shows in the server\'s words, the day\'s rows and not a run\'s', () => {
  it('says that the table holds what happened on the day, in order, and not that it is this run', async () => {
    await showing(MORNING)
    expect(answer()).toBe("Everything that happened on this day, in order: every read, every check, every AI step and every person's action.")
    expect(answer()).not.toMatch(/this run/)
  })

  it('keeps the note under the table, which says the rows are kept with the day and that the newest is at the top', async () => {
    await showing(MORNING)
    expect(log().getByText('Every row is kept unchanged with the day. Newest at the top.')).toBeTruthy()
  })
})

describe('Logs: says the date of a row wherever the rows are of more than one date', () => {
  it('says only the time while every row is of one date, as the server gave it', async () => {
    await showing(MORNING)
    expect(rowOf('Read alerts_check.csv as of 07:45.').getAllByRole('cell')[0]?.textContent).toBe('07:45:02')
    expect(log().queryByText(/more than one date/)).toBeNull()
  })

  it('says the date before the time of every row, and says in a line that the rows are of more than one date', async () => {
    await showing(TWO_DATES)
    expect(TWO_DATES.map((one) => rowOf(one.text).getAllByRole('cell')[0]?.textContent)).toEqual([
      '2026-12-03 15:57:12',
      '2026-12-03 16:02:40',
      '2026-12-04 07:45:02',
    ])
    expect(log().getByText('These rows are of more than one date, 2026-12-03 to 2026-12-04, so each time says its date. Times are UTC.')).toBeTruthy()
  })

  it('says the date in the panel of a row too', async () => {
    await showing(TWO_DATES)
    pick('Read borrow_check.csv for the run of the 3rd.')
    expect(panelFields().words[0]).toBe('2026-12-03 15:57:12')
  })

  it('counts a row that has no time by neither date, and says not recorded for its time', async () => {
    await showing([aRow({ n: 1, at: null, text: 'A row with no time.' }), ...TWO_DATES.slice(2)])
    expect(rowOf('A row with no time.').getAllByRole('cell')[0]?.textContent).toBe('not recorded')
    expect(log().queryByText(/more than one date/)).toBeNull()
  })
})

describe('Logs: opens at the newest rows, as the server gives them newest first', () => {
  it('asks the server for the newest first, and does not sort or turn over what it gives', async () => {
    const page = await showing(NUMBERED(30).reverse())
    expect(page.server.asked()).toContain('GET /api/logs?order=newest')
    expect(sentences()).toEqual(NUMBERED(30).reverse().slice(0, 25).map((one) => one.text))
  })

  it('opens on the first page, which holds the newest 25 rows, and Next 25 goes on to the older ones', async () => {
    const newest = NUMBERED(60).reverse()
    await showing(newest)
    expect(sentences()[0]).toBe('Row 60.')
    expect(sentences()).toEqual(newest.slice(0, 25).map((one) => one.text))
    expect(log().queryByRole('button', { name: 'First 25' })).toBeNull()
    fireEvent.click(log().getByRole('button', { name: 'Next 25' }))
    expect(sentences()).toEqual(newest.slice(25, 50).map((one) => one.text))
  })

  it('draws a log the server gave oldest first oldest first: it sorts nothing', async () => {
    await showing(NUMBERED(30))
    expect(sentences()).toEqual(NUMBERED(30).slice(0, 25).map((one) => one.text))
  })

  it('opens a log of one page whole', async () => {
    await showing(MORNING)
    expect(sentences()).toEqual(MORNING.map((one) => one.text))
    expect(main().queryByRole('button', { name: 'First 25' })).toBeNull()
  })
})
