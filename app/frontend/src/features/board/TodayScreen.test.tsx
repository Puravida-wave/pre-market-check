import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { cellsOf, part } from '../../test/parts'
import { aProcess, aProcessList } from '../../test/processes'
import { answer } from '../../test/screen'
import { aBoard, ANSWER, anOverview } from './test/answers'
import { board, drawn, marketsDrawn } from './test/boardPage'

describe('Today: can I trade each market at its open', () => {
  it('starts with the title and the server\'s own sentence for the day, whole, and is the screen of the first tab', async () => {
    board()
    await drawn()
    expect(screen.getByRole('heading', { level: 1, name: 'Today' })).toBeTruthy()
    expect(answer()).toBe(ANSWER)
    expect(screen.getByRole('link', { name: 'Today' }).getAttribute('aria-current')).toBe('page')
  })

  it('says the sentence as the server gave it, and counts, joins and words nothing of it', async () => {
    const said = 'Every market can trade at its open: Tokyo, London and New York are ready with exceptions. The first open is Tokyo at 00:00 UTC.'
    board(anOverview(), { 'GET /api/board': { json: aBoard({ answer: said }) } })
    await drawn()
    expect(answer()).toBe(said)
  })

  it('has the Logs sidebar docked beside it, outside its main, collapsed in a window narrower than 1280 px', async () => {
    board()
    await drawn()
    const side = await screen.findByRole('complementary', { name: 'Logs of the day' })
    expect(screen.getByRole('main').contains(side)).toBe(false)
    expect(within(side).getByRole('button', { name: 'Show the logs' })).toBeTruthy()
  })

  it('reads the board and the overview of the day the address names, once each', async () => {
    const page = board(anOverview(), undefined, '?day=best_case')
    await marketsDrawn()
    const asked = page.server.asked()
    expect(asked.filter((one) => one.includes('/api/overview'))).toEqual(['GET /api/overview?day=best_case'])
    expect(asked.filter((one) => one.includes('/api/board'))).toEqual(['GET /api/board?day=best_case'])
  })

  it('draws from top to bottom: the sentence, how fresh the data is, your morning, the markets, and the clock', async () => {
    board()
    await marketsDrawn()
    const main = screen.getByRole('main')
    const names = ['Your morning', 'Markets', "Today on each market's clock"]
    const regions = names.map((name) => within(main).getByRole('region', { name }))
    const places = [main.querySelector('[data-first-answer]'), main.querySelector('.dx-freshness'), ...regions]
    const follows = (at: number) => places[at - 1]?.compareDocumentPosition(places[at] ?? main) === Node.DOCUMENT_POSITION_FOLLOWING
    expect([1, 2, 3, 4].map(follows)).toEqual([true, true, true, true])
  })

  it('has no region cards, no table of checks by region, and no right column', async () => {
    board()
    await marketsDrawn()
    expect(screen.queryByRole('region', { name: 'The regions' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Checks by region' })).toBeNull()
    expect(screen.getByRole('main').querySelector('aside')).toBeNull()
  })

  it('leaves out what the server could not read of the clock in the clock\'s own place, in its sentence, and still draws the markets', async () => {
    board(anOverview({ clock: null, problems: [{ part: 'clock', sentence: 'The clocks could not be read.' }] }))
    await marketsDrawn()
    expect(screen.getByRole('group', { name: 'clock could not be read' }).textContent).toContain('The clocks could not be read.')
    expect(part('Markets')).toBeTruthy()
  })

  it('says the regions could not be read in the server\'s sentence over the markets, which still all stand, with no open time', async () => {
    board(anOverview({ regions: null, problems: [{ part: 'regions', sentence: 'trading_hours.csv could not be read.' }] }))
    await marketsDrawn()
    const markets = part('Markets')
    expect(markets.getByText('trading_hours.csv could not be read.')).toBeTruthy()
    expect(markets.getAllByRole('rowheader')).toHaveLength(4)
    expect(cellsOf(markets.getByRole('row', { name: /^London/ }))[0]).toBe('not given')
  })
})

describe('Today: how fresh it is, and the one button that runs the checks', () => {
  it('says when the data is as of, when the checks were done and who started them, in one line under the sentence', async () => {
    board(anOverview(), { 'GET /api/processes': { json: aProcessList([aProcess()]) } })
    await drawn()
    const line = await screen.findByText((_content, element) => element?.classList.contains('dx-freshness') === true
      && element.textContent === 'Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: Ana Ruiz')
    expect(line).toBeTruthy()
  })

  it('has Run the checks as its one main button, beside the line, which asks the name it runs under before anything is sent', async () => {
    board()
    await drawn()
    const button = screen.getByRole('button', { name: 'Run the checks' })
    expect(button.classList.contains('btn-primary')).toBe(true)
    expect(screen.getAllByRole('button', { name: 'Run the checks' })).toHaveLength(1)
    fireEvent.click(button)
    expect(await screen.findByRole('dialog', { name: 'Run the checks' })).toBeTruthy()
  })

  it('has no strip of the run, no bar of its steps and no button to open them: the Engine room has those', async () => {
    board()
    await drawn()
    expect(screen.queryByRole('group', { name: 'Where the run stands' })).toBeNull()
    expect(screen.queryByRole('list', { name: 'The steps of the run' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Open run steps' })).toBeNull()
  })
})
