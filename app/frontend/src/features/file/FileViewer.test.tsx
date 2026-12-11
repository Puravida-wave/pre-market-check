import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { pageOver } from '../../test/page'
import { nth } from '../../test/parts'
import { FileViewerProvider, useOpenFile, type FileTarget } from './FileViewer'

function Opener({ target }: { target: FileTarget }) {
  const open = useOpenFile()
  return <button type="button" onClick={() => open(target)}>Open</button>
}

const TARGET: FileTarget = { day: 'practice', file: 'trading_hours.csv', line: 3 }

const CSV = {
  path: 'trading_hours.csv',
  kind: 'csv',
  header: ['MIC', 'Open', 'Close'],
  rows: [
    { line: 2, cells: ['XLON', '08:00', '16:30'] },
    { line: 3, cells: ['XNAS', '', '16:00'] },
    { line: 4, cells: ['XTKS', '09:00', '15:00'] },
  ],
}

function opened(answers: Parameters<typeof pageOver>[0], target: FileTarget = TARGET) {
  const page = pageOver(answers)
  render(<FileViewerProvider><Opener target={target} /></FileViewerProvider>, { wrapper: page.wrapper })
  fireEvent.click(screen.getByRole('button', { name: 'Open' }))
  return page
}

describe('opening a file of a day', () => {
  it('asks the server for that file of that day, and names it and its line in the title', async () => {
    const page = opened({ 'GET /api/days/practice/file': { json: CSV } })
    expect(await screen.findByRole('heading', { name: 'trading_hours.csv, line 3' })).toBeTruthy()
    expect(page.server.asked()).toEqual(['GET /api/days/practice/file?path=trading_hours.csv'])
  })

  it('names only the file when no line is cited', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } }, { ...TARGET, line: null })
    expect(await screen.findByRole('heading', { name: 'trading_hours.csv' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: /as it arrived/ })).toBeNull()
  })

  it('is not drawn until something is opened', () => {
    const page = pageOver({})
    render(<FileViewerProvider><Opener target={TARGET} /></FileViewerProvider>, { wrapper: page.wrapper })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(page.server.asked()).toEqual([])
  })

  it('has no way to be asked for outside the page that gives it', () => {
    const page = pageOver({})
    expect(() => render(<Opener target={TARGET} />, { wrapper: page.wrapper })).toThrow(/outside a FileViewerProvider/)
  })
})

describe('a table file', () => {
  it('shows the cited row on its own under its column names, exactly as it arrived', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } })
    const row = await screen.findByRole('region', { name: 'Line 3 as it arrived' })
    expect(within(row).getAllByRole('term').map((term) => term.textContent)).toEqual(['MIC', 'Open', 'Close'])
    expect(within(row).getByText('XNAS')).toBeTruthy()
  })

  it('shows an empty cell as the word empty, never as a zero or a blank', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } })
    const row = await screen.findByRole('region', { name: 'Line 3 as it arrived' })
    expect(within(row).getByRole('img', { name: 'empty cell' }).textContent).toBe('empty')
  })

  it('shows the whole file with a line number for each row, and marks the cited one', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } })
    const whole = await screen.findByRole('region', { name: 'trading_hours.csv, every row' })
    expect(screen.getByRole('heading', { name: 'The whole file · 3 rows' })).toBeTruthy()
    const rows = within(whole).getAllByRole('row').slice(1)
    expect(rows.map((row) => within(row).getByRole('rowheader').textContent)).toEqual(['2', '3', '4'])
    expect(rows.map((row) => row.getAttribute('aria-current'))).toEqual([null, 'true', null])
  })

  it('keeps two columns of the same name as two columns', async () => {
    opened({ 'GET /api/days/practice/file': { json: { ...CSV, header: ['Note', 'Note', 'Close'] } } })
    const whole = await screen.findByRole('region', { name: 'trading_hours.csv, every row' })
    expect(within(whole).getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Line', 'Note', 'Note', 'Close'])
  })

  it('says why the cited line is not a row: it is the header, or it is not in the file', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } }, { ...TARGET, line: 1 })
    expect(await screen.findByText('Line 1 is the header: the names of the columns.')).toBeTruthy()
  })

  it('says it for a line past the end of the file', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } }, { ...TARGET, line: 99 })
    expect(await screen.findByText('Line 99 is not a row of this file.')).toBeTruthy()
  })

  it('says when the server sent only the start of the file, and never calls that the whole file', async () => {
    opened({ 'GET /api/days/practice/file': { json: { ...CSV, truncated: true } } })
    expect(await screen.findByText('Only the start of this file is shown: it has more rows or columns than these.')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'The first 3 rows of the file' })).toBeTruthy()
    expect(screen.queryByText(/whole file/)).toBeNull()
  })

  it('says lines, not rows or columns, when the file that was cut is text', async () => {
    const cut = { path: 'notes.txt', kind: 'text', lines: ['first'], truncated: true }
    opened({ 'GET /api/days/practice/file': { json: cut } }, { ...TARGET, file: 'notes.txt', line: null })
    expect(await screen.findByText('Only the start of this file is shown: it has more lines than these.')).toBeTruthy()
  })

  it('never says a cited line past the start the server sent is not a row of the file', async () => {
    opened({ 'GET /api/days/practice/file': { json: { ...CSV, truncated: true } } }, { ...TARGET, line: 6001 })
    expect(await screen.findByText('Line 6001 is not among the rows shown here.')).toBeTruthy()
    expect(screen.queryByText(/is not a row of this file/)).toBeNull()
  })

  it('says nothing of a cut when the server sent the whole file', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } })
    await screen.findByRole('heading', { name: 'The whole file · 3 rows' })
    expect(screen.queryByText(/Only the start/)).toBeNull()
  })
})

describe('a text file', () => {
  const TEXT = { path: 'notes.txt', kind: 'text', lines: ['first', '', 'third'] }

  it('shows its lines with their numbers, the cited one marked, and an empty line as the word empty', async () => {
    opened({ 'GET /api/days/practice/file': { json: TEXT } }, { day: 'practice', file: 'notes.txt', line: 3 })
    const lines = await screen.findByRole('region', { name: 'Lines of the file' })
    const items = within(lines).getAllByRole('listitem')
    expect(items.map((item) => item.getAttribute('aria-current'))).toEqual([null, null, 'true'])
    expect(within(nth(items, 1)).getByRole('img', { name: 'empty line' })).toBeTruthy()
    expect(within(nth(items, 0)).getByText('first')).toBeTruthy()
    expect(screen.queryByText(/Only the start/)).toBeNull()
  })

  it('says when the server sent only its first lines', async () => {
    opened({ 'GET /api/days/practice/file': { json: { ...TEXT, truncated: true } } }, { day: 'practice', file: 'notes.txt', line: null })
    expect(await screen.findByText('Only the start of this file is shown: it has more lines than these.')).toBeTruthy()
  })
})

describe('a file that does not open', () => {
  it('says so in the server\'s own sentence, and opens it when asked again', async () => {
    let answer: object = { status: 404, json: { error: { code: 'file_not_found', message: 'That file is not in this day.' } } }
    opened({ 'GET /api/days/practice/file': () => answer })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('This file did not open')
    expect(alert.textContent).toContain('That file is not in this day.')
    answer = { json: CSV }
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('region', { name: 'Line 3 as it arrived' })).toBeTruthy()
  })
})

describe('closing the file', () => {
  it('takes it off the screen and gives the keyboard back to what opened it', async () => {
    opened({ 'GET /api/days/practice/file': { json: CSV } })
    const opener = screen.getByRole('button', { name: 'Open' })
    opener.focus()
    await screen.findByRole('heading', { name: 'trading_hours.csv, line 3' })
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(opener)
  })

  it('does not ask the server again for a file it has already read', async () => {
    const page = opened({ 'GET /api/days/practice/file': { json: CSV } })
    await screen.findByRole('heading', { name: 'trading_hours.csv, line 3' })
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    fireEvent.click(screen.getByRole('button', { name: 'Open' }))
    await screen.findByRole('heading', { name: 'trading_hours.csv, line 3' })
    expect(page.server.asked()).toHaveLength(1)
  })
})
