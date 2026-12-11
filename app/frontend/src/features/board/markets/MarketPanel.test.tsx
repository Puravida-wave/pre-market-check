import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { TOM } from '../../../test/meta'
import { dialogNamed } from '../../../test/parts'
import { posted } from '../../../test/sent'
import { aBlocker, aBoard, anOverview, london, xetra } from '../test/answers'
import { board, openMarket } from '../test/boardPage'
import { asPerson, isMain, londonsPanelChoice } from '../test/holdPage'

const FILE = { path: 'alerts_check.csv', kind: 'csv', header: ['Alert', 'Status'], rows: [{ line: 2, cells: ['XLON_MD_Primary', 'Critical'] }] }

/** A paragraph of the panel that says exactly this: its words are spread over elements (a bold name), so it is found by its whole text. */
const says = (panel: ReturnType<typeof within>, text: string) => {
  const spoken = (_content: string, element: Element | null) => element?.tagName === 'P' && element.textContent === text
  return panel.getByText(spoken)
}

describe('a market in the panel on the right: what stops it', () => {
  it('is titled by the market, and says its status and when it opens before anything else', async () => {
    board()
    const panel = await openMarket('London')
    expect(says(panel, 'Not ready Opens 08:00 UTC')).toBeTruthy()
    expect(panel.getByRole('heading', { level: 3, name: 'What stops London' })).toBeTruthy()
  })

  it('names each blocker the board lists whole, with its owner and its next step, and the row of a file it rests on', async () => {
    board(anOverview(), { 'GET /api/days/practice/file': { json: FILE } })
    const panel = await openMarket('London')
    expect(says(panel, 'Stops it Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z')).toBeTruthy()
    expect(says(panel, 'Owner Platform Support · Next: Platform Support looks into it and checks again in 15 minutes.')).toBeTruthy()
    expect(panel.getByRole('button', { name: 'Open alerts_check.csv at line 2' }).textContent).toBe('alerts_check.csv · line 2')
  })

  it('says what the agents said of a blocker apart from what code said, or why there is none, as a result does', async () => {
    const noted = aBlocker({ agent_note: 'The primary feed has been down since 07:42.', note_checked: true, looked_into: true })
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [london({ blockers: [noted] })] }) } })
    const panel = await openMarket('London')
    expect(panel.getByText('The primary feed has been down since 07:42.')).toBeTruthy()
    expect(panel.getByText('Code · number check stands behind it')).toBeTruthy()
  })

  it('says "Not looked into yet" for a blocker the agents wrote nothing about', async () => {
    board()
    expect((await openMarket('London')).getByText('Not looked into yet.')).toBeTruthy()
  })

  it('lists a blocker that only needs a look as that, after the ones that stop the market', async () => {
    const look = aBlocker({ item: '1:BARC.L', blocks: false, text: 'The close of BARC.L differs between sources' })
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [london({ blockers: [aBlocker(), look] })] }) } })
    const panel = await openMarket('London')
    const stops = within(panel.getByRole('region', { name: 'What stops London' }))
    expect(stops.getAllByRole('listitem').map((item) => (item.querySelector('p')?.textContent ?? '').slice(0, 20))).toEqual([
      'Stops it Critical al', 'Needs a look The clo',
    ])
  })

  it('says no blocker is listed for a market with none, in words', async () => {
    board()
    expect((await openMarket('Xetra')).getByText('No blocker is listed for Xetra.')).toBeTruthy()
  })

  it('opens the file at the row after closing the panel: nothing opens inside what opened', async () => {
    const page = board(anOverview(), { 'GET /api/days/practice/file': { json: FILE } })
    const panel = await openMarket('London')
    fireEvent.click(panel.getByRole('button', { name: 'Open alerts_check.csv at line 2' }))
    expect(await screen.findByRole('heading', { name: 'alerts_check.csv, line 2' })).toBeTruthy()
    await waitFor(() => expect(document.querySelectorAll('dialog[open]')).toHaveLength(1))
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=alerts_check.csv')
  })
})

describe('a market in the panel on the right: the checks behind it', () => {
  it('lists the checks of its region under the outcomes the overview counts, in their order, each check as a button', async () => {
    board()
    const panel = await openMarket('London')
    const checks = within(panel.getByRole('region', { name: 'The checks of EU' }))
    expect(checks.getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual(['completed 4', 'discrepancy 6', 'missing evidence 1'])
    expect(within(checks.getByRole('group', { name: 'discrepancy 6' })).getAllByRole('button').map((row) => row.textContent)).toEqual([
      'Close prices1BARC.L: Reuters 301.60, others 301.55',
      'Admiral alerts5XLON_MD_Primary, Critical, 07:42',
    ])
  })

  it('says, under an outcome that no check of the table lists, that the table lists none, and invents no row', async () => {
    board()
    const completed = within((await openMarket('London')).getByRole('group', { name: 'completed 4' }))
    expect(completed.queryByRole('button')).toBeNull()
    expect(completed.getByText('The checks table lists none of them.')).toBeTruthy()
  })

  it('shows the checks of the region the market stands in, and no other: New York has the US ones', async () => {
    board()
    const panel = await openMarket('New York')
    expect(panel.getByRole('region', { name: 'The checks of US' })).toBeTruthy()
    expect(panel.queryByRole('region', { name: 'The checks of EU' })).toBeNull()
  })

  it('opens the result of a check for the region\'s cell, in its dialog, after closing the panel: nothing opens inside what opened', async () => {
    board()
    const panel = await openMarket('London')
    fireEvent.click(panel.getByRole('button', { name: /Close prices/ }))
    const result = within(await screen.findByRole('dialog', { name: 'Close prices · EU' }))
    expect(await result.findByText(/BARC\.L/, { exact: false })).toBeTruthy()
    await waitFor(() => expect(document.querySelectorAll('dialog[open]')).toHaveLength(1))
  })

  it('says the checks could not be read, in the server\'s sentence, when the table is null, and still says what stops the market', async () => {
    board(anOverview({ matrix: null, problems: [{ part: 'matrix', sentence: 'The checks table could not be built.' }] }))
    const panel = await openMarket('London')
    expect(await panel.findByText('The checks table could not be built.')).toBeTruthy()
    expect(panel.getByText('Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z', { exact: false })).toBeTruthy()
  })

  it('says the regions could not be read, in the server\'s sentence, when the overview has none, so no checks are shown for the market', async () => {
    board(anOverview({ regions: null, problems: [{ part: 'regions', sentence: 'trading_hours.csv could not be read.' }] }))
    const panel = await openMarket('London')
    expect(panel.getByText('trading_hours.csv could not be read.')).toBeTruthy()
    expect(panel.queryByRole('region', { name: /^The checks of/ })).toBeNull()
  })

  it('says the overview lists no region for a market the board has and the overview has not, and invents none', async () => {
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [london({ mic: 'XPAR', name: 'Paris' })] }) } })
    const panel = await openMarket('Paris')
    expect(panel.getByText('The overview lists no region for Paris, so it shows none of its checks.')).toBeTruthy()
  })
})

describe('a market in the panel on the right: hold or trade it, under your own name', () => {
  it('offers the first step for this market, with Hold as the main button while a blocker stands', async () => {
    const { hold, trade } = await londonsPanelChoice(TOM)
    expect([isMain(hold), isMain(trade), hold.getAttribute('aria-disabled')]).toEqual([true, false, null])
  })

  it('offers it for a market with no blocker too, with Trade as the main button, so that a market that can trade is decided from the same place', async () => {
    await asPerson(TOM, undefined, aBoard({ markets: [xetra()] }))
    const choice = within((await openMarket('Xetra')).getByRole('group', { name: 'Hold or trade Xetra' }))
    expect([isMain(choice.getByRole('button', { name: 'Hold Xetra' })), isMain(choice.getByRole('button', { name: 'Trade Xetra' }))]).toEqual([false, true])
  })

  it('turns both off, and says why in the server\'s terms, for a market that is not due yet', async () => {
    await asPerson(TOM)
    const choice = within((await openMarket('New York')).getByRole('group', { name: 'Hold or trade New York' }))
    expect(choice.getByRole('button', { name: 'Hold New York' }).getAttribute('aria-disabled')).toBe('true')
    expect(choice.getByText('New York is not due yet, so there is nothing to hold or trade yet.')).toBeTruthy()
  })

  it('closes the panel and asks in its own dialog, on the market as it was read: nothing opens inside what opened', async () => {
    const { hold } = await londonsPanelChoice(TOM)
    fireEvent.click(hold)
    const dialog = await dialogNamed('Hold London')
    await waitFor(() => expect(document.querySelectorAll('dialog[open]')).toHaveLength(1))
    expect(dialog.getByText('What is open on London')).toBeTruthy()
  })

  it('sends nothing at the first press, and at the confirm sends the day, the market, the choice, the name and its digest', async () => {
    const { page, hold } = await londonsPanelChoice(TOM)
    fireEvent.click(hold)
    const dialog = await dialogNamed('Hold London')
    expect(posted(page)).toEqual([])
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm hold' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([
      { day: 'practice', market: 'XLON', decision: 'hold', by: 'Tom Baker', digest: 'digest-xlon-1' },
    ]))
  })
})
