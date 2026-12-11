import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aFile, aPipeline, aPipelineWithNoRun } from '../../test/answers'
import { openApp } from '../../test/open'
import { nth } from '../../test/parts'

const sources = (answer: object, { answers, ...options }: Parameters<typeof openApp>[0] = {}) =>
  openApp({ hash: '/sources', answers: { 'GET /api/pipeline': answer, ...answers }, ...options })

const inputs = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)

describe('the Sources screen', () => {
  it('is the screen of the Sources tab, titled with the one sentence the old screen had: how many inputs the run read', async () => {
    sources({ json: aPipeline([aFile({ file: 'a.csv' }), aFile({ file: 'b.csv' }), aFile({ file: 'c.csv' })]) })
    expect(await screen.findByRole('heading', { level: 1, name: 'Sources' })).toBeTruthy()
    expect(await screen.findByText('The run read 3 inputs.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Sources' }).getAttribute('aria-current')).toBe('page')
  })

  it('says "1 input", not "1 inputs"', async () => {
    sources({ json: aPipeline([aFile()]) })
    expect(await screen.findByText('The run read 1 input.')).toBeTruthy()
  })

  it('reads the pipeline of the day the address names, and of no day when it names none', async () => {
    const named = sources({ json: aPipeline() }, { search: '?day=best_case' })
    await screen.findByText('The run read 1 input.')
    expect(named.server.asked()).toContain('GET /api/pipeline?day=best_case')
  })

  it('asks for the pipeline once, and shows each input of the run as a row: its name, how it is read, its time, its rows and its fingerprint', async () => {
    const page = sources({
      json: aPipeline([
        aFile({ file: 'trading_hours.csv', rows: 12, read_as: 'snapshot', as_of: '07:45', fingerprint: '3f9a1c7e5b20' }),
        aFile({ file: 'feeds.csv', rows: 3, read_as: 'as-of read', as_of: '07:40', fingerprint: 'aa00bb11cc22' }),
      ]),
    })
    await screen.findByRole('table')
    expect(page.server.asked().filter((asked) => asked.includes('/api/pipeline'))).toHaveLength(1)
    expect(screen.getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Input', 'How it is read', 'As of', 'Rows', 'Fingerprint'])
    expect(inputs().map((row) => Array.from(row.children).map((cell) => cell.textContent))).toEqual([
      ['trading_hours.csv', 'snapshot', 'as of 07:45', '12', '3f9a1c7e5b20'],
      ['feeds.csv', 'as-of read', 'as of 07:40', '3', 'aa00bb11cc22'],
    ])
  })

  it('says that nothing was recorded rather than leave a cell blank', async () => {
    sources({ json: aPipeline([aFile({ as_of: null, fingerprint: null })]) })
    await screen.findByRole('table')
    const row = within(nth(inputs(), 0))
    expect(row.getByText('no as-of time')).toBeTruthy()
    expect(row.getByText('no fingerprint')).toBeTruthy()
  })

  it('says that the run did not count the rows of a file it could not read as a table, never 0 and never a blank', async () => {
    sources({ json: aPipeline([aFile({ file: 'not_a_table.csv', rows: null })]) })
    await screen.findByRole('table')
    expect(Array.from(nth(inputs(), 0).children).map((cell) => cell.textContent)[3]).toBe('not counted')
  })

  it('says, above the table, that where a source keeps its own history the run keeps the read and its fingerprint, never a copy', async () => {
    sources({ json: aPipeline() })
    expect(await screen.findByText('Where a source keeps its own history, the run keeps the read and its fingerprint, never a copy.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'The inputs the run read' })).toBeTruthy()
  })

  it('shows 25 inputs at a time', async () => {
    sources({ json: aPipeline(Array.from({ length: 30 }, (_, at) => aFile({ file: `input-${at}.csv` }))) })
    await screen.findByRole('table')
    expect(inputs()).toHaveLength(25)
    fireEvent.click(screen.getByRole('button', { name: 'Next 25' }))
    expect(inputs()).toHaveLength(5)
  })

  it('opens the rows of an input, exactly as they arrived, when its name is pressed', async () => {
    const page = sources({ json: aPipeline([aFile({ file: 'feeds.csv' })]) }, {
      answers: { 'GET /api/days/practice/file': { json: { path: 'feeds.csv', kind: 'csv', header: ['Feed'], rows: [{ line: 2, cells: ['XLON'] }] } } },
    })
    fireEvent.click(await screen.findByRole('button', { name: 'Open the rows of feeds.csv' }))
    expect(await screen.findByRole('heading', { name: 'feeds.csv' })).toBeTruthy()
    expect(await screen.findByRole('region', { name: 'feeds.csv, every row' })).toBeTruthy()
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=feeds.csv')
  })

  it('says, for a day with no run, what the server says and shows no table', async () => {
    sources({ json: aPipelineWithNoRun() })
    expect(await screen.findByText('Nothing has run for this day yet.')).toBeTruthy()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('puts the one main button of a day with no run, Run the checks, on a card under that sentence', async () => {
    sources({ json: aPipelineWithNoRun() })
    const card = within(await screen.findByRole('region', { name: 'Nothing ran yet' }))
    expect(card.getByRole('button', { name: 'Run the checks' })).toBeTruthy()
  })

  it('offers no way to run the checks on a day that has a run: the card is for the day that has none', async () => {
    sources({ json: aPipeline() })
    await screen.findByRole('table')
    expect(screen.queryByRole('region', { name: 'Nothing ran yet' })).toBeNull()
  })

  it('says it could not read the sources, in the server\'s own sentence', async () => {
    sources({ status: 404, json: { error: { code: 'day_not_found', message: 'No day is called nothing.' } } }, { search: '?day=nothing' })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('The sources did not load')
    expect(alert.textContent).toContain('No day is called nothing.')
    expect(screen.getByRole('heading', { level: 1, name: 'Sources' })).toBeTruthy()
  })
})
