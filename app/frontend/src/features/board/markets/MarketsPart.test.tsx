import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { cellsOf, dialogNamed, nth } from '../../../test/parts'
import { aBlocker, aBoard, anOverview, london, tokyo, xetra } from '../test/answers'
import { board, marketsDrawn } from '../test/boardPage'

const markets = () => within(screen.getByRole('region', { name: 'Markets' }))
const rowOf = (name: string) => markets().getByRole('row', { name: new RegExp(`^${name}`) })
const NEW_YORK_STOP = 'Critical alert (Engine), not acknowledged, raised 2026-11-04T07:28:11Z'

describe('Today: one table of the markets, in the order they open', () => {
  it('has a row for each market of the board, under the six columns a trader reads before an open, closed markets last', async () => {
    board()
    await marketsDrawn()
    expect(markets().getAllByRole('columnheader').map((head) => head.textContent)).toEqual([
      'Market', 'Opens (UTC)', 'Status', 'What stops it', 'Owner', 'Next step',
    ])
    expect(markets().getAllByRole('rowheader').map((head) => head.textContent)).toEqual(['London', 'Xetra', 'New York', 'Tokyo'])
  })

  it('says for each market when it opens in the overview\'s time, its status in code\'s words, and what stops it, as the board gives them', async () => {
    board()
    await marketsDrawn()
    expect(cellsOf(rowOf('London'))).toEqual([
      '08:00', 'Not ready', 'Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z', 'Platform Support',
      'Platform Support looks into it and checks again in 15 minutes.',
    ])
    expect(cellsOf(rowOf('New York'))).toEqual([
      '14:30', 'Not due yet', NEW_YORK_STOP, 'ATI', 'XNAS opens at 14:30Z and its connections are due from 13:30Z. Check again before it opens.',
    ])
  })

  it('says a market with no blocker has none listed, and leaves its owner and next step empty rather than invent them', async () => {
    board()
    await marketsDrawn()
    expect(cellsOf(rowOf('Xetra'))).toEqual(['08:00', 'Ready with exceptions', 'No blocker listed', '', ''])
    expect(cellsOf(rowOf('Tokyo'))).toEqual(['00:00', 'Closed', 'No blocker listed', '', ''])
  })

  it('says under a market\'s status the latest hold or trade the board lists for it, who made it and when, and nothing under the others', async () => {
    const held = { market: 'XLON', decision: 'hold', by: 'Tom Baker', at: '07:50', recorded_at: '2026-12-01T21:40:00Z' }
    const traded = { ...held, market: 'XETR', decision: 'trade', recorded_at: '2026-12-01T21:42:00Z' }
    const later = { ...held, decision: 'trade', recorded_at: '2026-12-01T21:45:00Z' }
    board(anOverview(), { 'GET /api/board': { json: aBoard({ decisions: [held, traded, later] }) } })
    await marketsDrawn()
    expect(cellsOf(rowOf('London'))[1]).toBe('Not readyTrade · Tom Baker, 21:45')
    expect(cellsOf(rowOf('Xetra'))[1]).toBe('Ready with exceptionsTrade · Tom Baker, 21:42')
    expect(cellsOf(rowOf('Tokyo'))[1]).toBe('Closed')
  })

  it('says the first blocker whole and how many more stand, counted from the board\'s list', async () => {
    const stops = [aBlocker(), aBlocker({ item: '3:UBS', text: 'UBS has not answered' }), aBlocker({ item: '4:JPM', text: 'J.P. Morgan is below its limit' })]
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [london({ blockers: stops }), xetra()] }) } })
    await marketsDrawn()
    const stopsCell = nth(within(rowOf('London')).getAllByRole('cell'), 2)
    expect(stopsCell.textContent).toBe('Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z and 2 more')
  })

  it('says a first blocker that only needs a look is that, and not a stop', async () => {
    const look = aBlocker({ blocks: false, text: 'The close of BARC.L differs between sources' })
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [xetra({ blockers: [look] })] }) } })
    await marketsDrawn()
    expect(nth(within(rowOf('Xetra')).getAllByRole('cell'), 2).textContent).toBe('Needs a look The close of BARC.L differs between sources')
  })

  it('says a market\'s open is not given when the overview gives none, and still lists the market', async () => {
    const overview = anOverview()
    const regions = (overview.regions ?? []).map((region) => ({ ...region, markets: region.markets.filter((market) => market.mic !== 'XETR') }))
    board(anOverview({ regions }))
    await marketsDrawn()
    expect(cellsOf(rowOf('Xetra')).slice(0, 2)).toEqual(['not given', 'Ready with exceptions'])
    expect(markets().getAllByRole('rowheader').map((head) => head.textContent)).toEqual(['London', 'New York', 'Xetra', 'Tokyo'])
  })

  it('says the board lists no market, in words, when it lists none', async () => {
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [] }) } })
    await marketsDrawn()
    expect(markets().getByText('The board lists no market.')).toBeTruthy()
    expect(markets().queryByRole('table')).toBeNull()
  })

  it('draws a status the page has no words for in the server\'s word, so that no market is hidden', async () => {
    board(anOverview(), { 'GET /api/board': { json: aBoard({ markets: [tokyo({ status: 'on_hold' })] }) } })
    await marketsDrawn()
    expect(cellsOf(rowOf('Tokyo'))[1]).toBe('on hold')
  })
})

describe('Today: a row opens its market', () => {
  it('is one button over the whole row, named for the market, and opens the market in the panel on the right', async () => {
    board()
    await marketsDrawn()
    const opener = within(rowOf('London')).getAllByRole('button')[0]
    expect(opener?.textContent).toBe('London')
    expect(opener?.classList.contains('dx-row-stretch')).toBe(true)
    fireEvent.click(opener ?? document.body)
    await dialogNamed('London')
    expect(screen.getByRole('dialog', { name: 'London' }).classList.contains('side')).toBe(true)
  })

  it('gives the keyboard back to the row when the panel closes', async () => {
    board()
    await marketsDrawn()
    const opener = within(rowOf('Xetra')).getByRole('button', { name: 'Xetra' })
    opener.focus()
    fireEvent.click(opener)
    await dialogNamed('Xetra')
    fireEvent(screen.getByRole('dialog', { name: 'Xetra' }), new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })
})
