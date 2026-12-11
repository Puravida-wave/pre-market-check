import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MORNING } from '../../test/logRows'
import { main, panel, panelFields, pick, showing } from './test/logsPage'

const READ = 'Read alerts_check.csv as of 07:45.'
const NO_DETAIL = 'Approved the draft to ATI.'
const NO_SOURCE = 'Ran the 18 checks for practice, every market judged at 07:45.'
const NO_REFERENCE = 'Handed ENG-003 to the systems helper.'

const stubClipboard = (writeText: (text: string) => Promise<void>) => {
  Object.defineProperty(window.navigator, 'clipboard', { configurable: true, value: { writeText } })
}

afterEach(() => {
  Reflect.deleteProperty(window.navigator, 'clipboard')
})

describe('Logs: the panel of the row that was clicked', () => {
  it('says what a click does until a row is chosen', async () => {
    await showing(MORNING)
    expect(panel().getByText('Choose a row of the log to see who did it, what the guard said and what it read.')).toBeTruthy()
  })

  it("shows the row: its sentence, who, its step and result, and the seven fields in the server's words", async () => {
    await showing(MORNING)
    pick(READ)
    expect(panel().getByRole('heading', { level: 2, name: READ })).toBeTruthy()
    expect(panel().getByText('Step 03 · Load inputs')).toBeTruthy()
    expect(panelFields()).toEqual({
      labels: ['When', 'Who', 'Action', 'Target', 'Guard', 'Receipt', 'Used in'],
      words: ['07:45:02', 'Code', 'read a file', 'inputs/practice/alerts_check.csv', 'allowed', 'sha256 ae8b1c18', 'Run checks'],
    })
  })

  it('marks the chosen row as pressed, and no other', async () => {
    await showing(MORNING)
    pick(READ)
    expect(main().getByRole('button', { name: READ, pressed: true })).toBeTruthy()
    expect(main().getAllByRole('button', { pressed: true }).map((one) => one.textContent)).toEqual(['All', READ])
  })

  it('says not recorded for every part the server could not give, a row with no detail at all included', async () => {
    await showing(MORNING)
    pick(NO_DETAIL)
    expect(panelFields().words).toEqual(['07:56:00', 'Ana Ruiz', 'not recorded', 'not recorded', 'not recorded', 'not recorded', 'not recorded'])
    expect(panel().getAllByText('not recorded')).toHaveLength(6)
  })

  it('shows what the row read as it arrived, and says not recorded when it read nothing the server kept', async () => {
    await showing(MORNING)
    pick(READ)
    expect(panel().getByText(/ENG-003/)).toBeTruthy()
    pick(NO_SOURCE)
    expect(panel().queryByText(/ENG-003/)).toBeNull()
    expect(panel().getAllByText('not recorded')).toHaveLength(1)
  })
})

/** The file the row of the sample morning was read from, as the server answers a read of it. */
const THE_FILE = { path: 'inputs/practice/alerts_check.csv', kind: 'csv', header: ['alert_id'], rows: [{ line: 3, cells: ['ENG-003'] }] }

describe('Logs: the two buttons of the panel', () => {
  it('opens the row in the file it was read from, at its line, in the drawer that shows a file', async () => {
    const page = await showing(MORNING, {
      answers: { 'GET /api/days/practice/file': { json: THE_FILE } },
      search: '?day=practice',
    })
    pick(READ)
    fireEvent.click(panel().getByRole('button', { name: 'Open the row in its source' }))
    expect(await screen.findByRole('dialog', { name: 'inputs/practice/alerts_check.csv, line 3' })).toBeTruthy()
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=inputs%2Fpractice%2Falerts_check.csv')
  })

  it('cannot open a row that names no file, and says why', async () => {
    await showing(MORNING)
    pick(NO_SOURCE)
    const button = panel().getByRole('button', { name: 'Open the row in its source' })
    expect(button.getAttribute('aria-disabled')).toBe('true')
    expect(panel().getByText('This row does not name the file and line it was read from.')).toBeTruthy()
    fireEvent.click(button)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('copies the reference of the row, as the server gave it, and says it was copied', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined)
    stubClipboard(writeText)
    await showing(MORNING)
    pick(READ)
    fireEvent.click(panel().getByRole('button', { name: 'Copy reference' }))
    await waitFor(() => expect(panel().getByText('Copied.')).toBeTruthy())
    expect(writeText).toHaveBeenCalledExactlyOnceWith('alerts_check.csv')
  })

  it('says so when the browser does not let the page copy', async () => {
    stubClipboard(vi.fn<(text: string) => Promise<void>>().mockRejectedValue(new Error('denied')))
    await showing(MORNING)
    pick(READ)
    fireEvent.click(panel().getByRole('button', { name: 'Copy reference' }))
    expect(await panel().findByText('The browser did not let the page copy it.')).toBeTruthy()
  })

  it('cannot copy a row that has no reference, and says why', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined)
    stubClipboard(writeText)
    await showing(MORNING)
    pick(NO_REFERENCE)
    fireEvent.click(panel().getByRole('button', { name: 'Copy reference' }))
    expect(panel().getByText('This row has no reference to copy.')).toBeTruthy()
    expect(writeText).not.toHaveBeenCalled()
  })

  it('says what the last copy said only for the row it was made on', async () => {
    stubClipboard(vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined))
    await showing(MORNING)
    pick(READ)
    fireEvent.click(panel().getByRole('button', { name: 'Copy reference' }))
    await waitFor(() => expect(panel().getByText('Copied.')).toBeTruthy())
    pick(NO_SOURCE)
    expect(panel().queryByText('Copied.')).toBeNull()
  })
})
