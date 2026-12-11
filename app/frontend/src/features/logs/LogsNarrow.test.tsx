import { fireEvent } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aRow, manyRows, MORNING } from '../../test/logRows'
import { log, main, panel, pick, sentences, showing } from './test/logsPage'

const press = (name: string) => fireEvent.click(main().getByRole('button', { name }))
const search = (query: string) => fireEvent.change(main().getByRole('searchbox', { name: 'Search rows, IDs or people' }), { target: { value: query } })
const sayingOf = (...at: number[]) => MORNING.filter((one) => at.includes(one.n)).map((one) => one.text)
const BUTTONS = ['Reads', 'Checks', 'AI steps', 'Blocked', 'People']

describe('Logs: the buttons and the search narrow the rows the server gave', () => {
  it('has the six buttons of the contract, All pressed to begin with, and no menu', async () => {
    await showing(MORNING)
    expect(main().getByRole('button', { name: 'All', pressed: true })).toBeTruthy()
    expect(BUTTONS.map((name) => main().getByRole('button', { name, pressed: false }).textContent)).toEqual(BUTTONS)
    expect(main().queryByRole('combobox')).toBeNull()
    expect(main().queryByRole('listbox')).toBeNull()
  })

  it.each([
    ['Reads', [1]],
    ['Checks', [2]],
    ['AI steps', [3, 4]],
    ['Blocked', [4]],
    ['People', [5]],
    ['All', [1, 2, 3, 4, 5, 6]],
  ])('shows under %s the rows the server put there', async (button, rows) => {
    await showing(MORNING)
    press(button)
    expect(sentences()).toEqual(sayingOf(...rows))
    expect(main().getByRole('button', { name: button, pressed: true })).toBeTruthy()
  })

  it("goes by the server's group and not by who did the row or what it says", async () => {
    const odd = aRow({ n: 7, at: '2026-11-04T07:58:00Z', kind: 'ai', group: 'checks', text: 'Read the draft for the owner.' })
    await showing([...MORNING, odd])
    press('AI steps')
    expect(sentences()).not.toContain(odd.text)
    press('Checks')
    expect(sentences()).toContain(odd.text)
  })

  it.each(BUTTONS)('leaves out of %s the row the server gave no group', async (button) => {
    await showing(MORNING)
    press(button)
    expect(sentences()).not.toContain('The scheduler woke the recheck job.')
  })

  it('shows a blocked row under Blocked whatever its group, and under its own group too', async () => {
    const stopped = aRow({ n: 7, at: '2026-11-04T07:58:00Z', group: 'reads', blocked: true, text: 'A read the guard stopped.' })
    await showing([...MORNING, stopped])
    press('Blocked')
    expect(sentences()).toEqual([...sayingOf(4), stopped.text])
    press('Reads')
    expect(sentences()).toContain(stopped.text)
  })

  it.each([
    ['its words', 'alerts_check', [1]],
    ['an id', 'ENG-003', [3]],
    ['a name', 'ana ruiz', [5]],
    ['its reference', 'DRAFT-7', [5]],
  ])('finds a row by %s, whatever the case', async (_, query, rows) => {
    await showing(MORNING)
    search(query)
    expect(sentences()).toEqual(sayingOf(...rows))
  })

  it('works on the rows the buttons left, and says in words how many of the rows it shows', async () => {
    await showing(MORNING)
    expect(main().getByText('6 of 6 rows')).toBeTruthy()
    press('AI steps')
    search('approve')
    expect(sentences()).toEqual(sayingOf(4))
    expect(main().getByText('1 of 6 rows')).toBeTruthy()
  })

  it('says that no row answers when the words match none, and the table comes back when they are cleared', async () => {
    await showing(MORNING)
    search('no such words')
    expect(log().getByText('No row of the log answers to this.')).toBeTruthy()
    search('')
    expect(sentences()).toEqual(MORNING.map((one) => one.text))
  })

  it('no longer shows the selected row in the panel once it is narrowed away', async () => {
    await showing(MORNING)
    pick('Approved the draft to ATI.')
    expect(panel().getByRole('heading', { name: 'Approved the draft to ATI.' })).toBeTruthy()
    press('Reads')
    expect(panel().queryByRole('heading')).toBeNull()
    expect(panel().getByText(/Choose a row of the log/)).toBeTruthy()
  })
})

describe('Logs: 25 rows to a page', () => {
  it('shows the first 25 rows and Next 25, and then the rest with a way back to the first', async () => {
    const day = manyRows(30)
    await showing(day)
    expect(sentences()).toEqual(day.slice(0, 25).map((one) => one.text))
    fireEvent.click(log().getByRole('button', { name: 'Next 25' }))
    expect(sentences()).toEqual(day.slice(25).map((one) => one.text))
    fireEvent.click(log().getByRole('button', { name: 'First 25' }))
    expect(sentences()).toHaveLength(25)
  })

  it('offers no Next 25 for exactly 25 rows: a page that holds no row is not offered', async () => {
    await showing(manyRows(25))
    expect(sentences()).toHaveLength(25)
    expect(log().queryByRole('button', { name: /^Next/ })).toBeNull()
  })

  it('starts again at the first page when the buttons or the search change the rows', async () => {
    await showing(manyRows(30))
    fireEvent.click(log().getByRole('button', { name: 'Next 25' }))
    search('step 30 of')
    expect(sentences()).toEqual(['Step 30 of the long morning.'])
    expect(log().queryByRole('button', { name: 'First 25' })).toBeNull()
  })
})
