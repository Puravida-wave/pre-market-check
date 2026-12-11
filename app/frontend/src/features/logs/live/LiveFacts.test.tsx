import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aLiveLine, aLive } from '../../../test/live'
import { aLogs, aRow, MORNING } from '../../../test/logRows'
import { dialogNamed, fieldsOf } from '../../../test/parts'
import { findLog, openLive } from './test/livePage'

const SENTENCE = 'Run checks: XLON'
const FILE = { path: 'trading_hours.csv', kind: 'csv', header: ['Env', 'Region'], rows: [{ line: 6, cells: ['PROD', 'EU'] }] }

/** A check item as the server records it: its result, its step, and the row it cites as a list, each with its file, its line and its fields. */
const CITING = aRow({
  n: 7,
  at: '2026-11-04T07:50:00Z',
  text: SENTENCE,
  result: 'missing evidence',
  step: { n: 4, name: 'Run checks' },
  detail: {
    action: 'judged',
    target: 'XLON',
    guard: null,
    receipt: null,
    used_in: null,
    read: [{ file: 'trading_hours.csv', line: 6, fields: { Env: 'PROD', Region: 'EU', Name: 'XLON' } }],
  },
})

/** The line of the live log that the row stands for, as the guard's log gives it: the key of the row, which is how the page finds the row. */
const lineOf = (row: typeof CITING) => aLiveLine({ id: `g${row.n}`, source: 'guard', who: 'Code', at: row.at, text: row.text, ref: `g${row.n}` })

/** The line opened in the panel, once it has opened. */
async function opened(row = CITING) {
  const kept = { ...row, ref: `g${row.n}` }
  const page = openLive({
    live: aLive({ lines: [lineOf(row)] }),
    answers: { 'GET /api/logs': { json: aLogs({ timeline: [kept, ...MORNING] }) }, 'GET /api/days/practice/file': { json: FILE } },
  })
  fireEvent.click(await (await findLog()).findByRole('button', { name: row.text }))
  return { page, panel: await dialogNamed(row.text) }
}

describe('the panel of a line of the live log says what the other panels say, in their layout', () => {
  it('says when, who, the action, the target, the guard, the receipt and where it was used, as the drawer lays fields out', async () => {
    const { panel } = await opened()
    await waitFor(() => expect(fieldsOf(panel)).toEqual({
      When: '07:50:00', Who: 'Code', Action: 'judged', Target: 'XLON', Guard: 'not recorded', Receipt: 'not recorded', 'Used in': 'not recorded',
    }))
    expect(panel.getAllByRole('term')[0]?.closest('dl')?.classList.contains('dx-fields')).toBe(true)
  })

  it('keeps who, the step and the result apart in words, so that they never run together', async () => {
    const { panel } = await opened()
    expect((await panel.findByText('Step 04 · Run checks')).parentElement?.textContent).toBe('Code Step 04 · Run checks missing evidence')
  })

  it('says what it read as the file and the line, then its fields as a table of two columns, with no quotation marks', async () => {
    const { panel } = await opened()
    expect(await panel.findByText('trading_hours.csv · line 6')).toBeTruthy()
    const table = panel.getByRole('table', { name: 'Fields of trading_hours.csv line 6' })
    expect(within(table).getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Field', 'Value'])
    expect(within(table).getAllByRole('row').slice(1).map((row) => row.textContent)).toEqual(['EnvPROD', 'RegionEU', 'NameXLON'])
    expect(panel.queryByText(/"/)).toBeNull()
  })

  it('says it was not recorded when the line read nothing, and shows what it is given that is not a cited row as it arrived', async () => {
    const detail = { action: 'a', target: 'b', guard: null, receipt: null, used_in: null, read: null }
    const none = await opened(aRow({ n: 8, at: '2026-11-04T07:51:00Z', text: 'Nothing read.', detail }))
    expect(await none.panel.findByText('What it read')).toBeTruthy()
    expect(none.panel.getAllByText('not recorded').length).toBeGreaterThan(0)
  })
})

describe('the panel of a line of the live log opens the row in its source', () => {
  it('has the button on for a line that cites a file and a line, and opens that line of the file after the panel has closed', async () => {
    const { page, panel } = await opened()
    const source = await panel.findByRole('button', { name: 'Open the row in its source' })
    expect(source.hasAttribute('aria-disabled')).toBe(false)
    fireEvent.click(source)
    expect(await screen.findByRole('heading', { name: 'trading_hours.csv, line 6' })).toBeTruthy()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: SENTENCE })).toBeNull())
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=trading_hours.csv')
  })

  it('has the button off, with its reason, for a line that cites no file', async () => {
    const { panel } = await opened(aRow({ n: 9, at: '2026-11-04T07:52:00Z', text: 'Cited nothing.' }))
    const source = await panel.findByRole('button', { name: 'Open the row in its source' })
    expect(source.getAttribute('aria-disabled')).toBe('true')
    expect(panel.getByText('This row does not name the file and line it was read from.')).toBeTruthy()
  })
})
