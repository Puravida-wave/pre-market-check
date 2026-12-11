import { describe, expect, it } from 'vitest'
import { aBoard, anOverview, london, newYork, tokyo, xetra } from '../test/answers'
import { marketRows } from './marketRows'

const regions = () => anOverview().regions
const names = (rows: ReturnType<typeof marketRows>) => rows.map((row) => row.market.name)

describe('the markets of the board, in the order of their opens', () => {
  it('puts the markets that still open first, by the time each opens, and the closed one last, whatever order the board gave', () => {
    const rows = marketRows([tokyo(), newYork(), london(), xetra()], regions())
    expect(names(rows)).toEqual(['London', 'Xetra', 'New York', 'Tokyo'])
  })

  it('keeps the board\'s order for markets that open at the same time', () => {
    expect(names(marketRows([xetra(), london()], regions()))).toEqual(['Xetra', 'London'])
    expect(names(marketRows([london(), xetra()], regions()))).toEqual(['London', 'Xetra'])
  })

  it('says for each market when it opens, in the overview\'s own time, and which region it stands in', () => {
    const [first] = marketRows(aBoard().markets, regions())
    expect(first?.opens).toBe('2026-11-04T08:00:00Z')
    expect(first?.region?.region).toBe('EU')
  })

  it('puts a market the overview gives no open for after those that have one, and never makes one up', () => {
    const [first, last] = marketRows([london({ mic: 'XPAR', name: 'Paris' }), newYork()], regions())
    expect(first?.market.name).toBe('New York')
    expect(last).toMatchObject({ opens: null, region: null })
  })

  it('keeps every market of the board when the overview could not be read, none of them with an open', () => {
    const rows = marketRows(aBoard().markets, null)
    expect(names(rows)).toEqual(['London', 'Xetra', 'New York', 'Tokyo'])
    expect(rows.map((row) => row.opens)).toEqual([null, null, null, null])
  })

  it('leaves the board\'s own list as it was', () => {
    const board = [tokyo(), london()]
    marketRows(board, regions())
    expect(board.map((market) => market.name)).toEqual(['Tokyo', 'London'])
  })
})
