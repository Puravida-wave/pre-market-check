import type { BoardMarket, OverviewRegion } from '../types'

/** A market of the board with what the day's overview says of it: where it opens, and the region whose checks stand behind it. */
export interface MarketRow {
  market: BoardMarket
  /** The region of the overview that lists this market, by its mic; null when the overview lists it in none or could not be read. */
  region: OverviewRegion | null
  /** When it opens, as the overview gives it (UTC); null when the overview gives none. */
  opens: string | null
}

/** Which of two comes first: -1, 0 or 1. Moments the server gives in UTC, all written alike, are in time order when they are in text order. */
const earlier = (first: string | number, second: string | number): number => {
  if (first < second) return -1
  return first > second ? 1 : 0
}

const closedLast = (row: MarketRow): number => (row.market.status === 'closed' ? 1 : 0)

/** By when they open; a market with no open time comes after those that have one. */
function byOpen(first: string | null, second: string | null): number {
  if (first === null || second === null) return earlier(first === null ? 1 : 0, second === null ? 1 : 0)
  return earlier(first, second)
}

const byOpening = (first: MarketRow, second: MarketRow): number => earlier(closedLast(first), closedLast(second)) || byOpen(first.opens, second.opens)

/**
 * The markets of the board, one row each, in the order they open: the markets that still open by the time each opens, then those with no open time,
 * then the closed ones, the order of the server's own sentence for the day. Markets that open together keep the board's order. The board gives the
 * markets and their status; the overview gives when each opens, by its mic. A market is never dropped for want of an open, and none is made up.
 */
export function marketRows(markets: readonly BoardMarket[], regions: readonly OverviewRegion[] | null): MarketRow[] {
  const rows = markets.map((market): MarketRow => {
    const region = regions?.find((one) => one.markets.some((listed) => listed.mic === market.mic)) ?? null
    const opens = region?.markets.find((listed) => listed.mic === market.mic)?.open_utc ?? null
    return { market, region, opens }
  })
  return rows.sort(byOpening)
}
