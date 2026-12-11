import { hhmm } from '@shared/lib/clock'
import { NOT_RECORDED } from '../../../components/NotRecorded'
import type { Board } from '../types'

/** One hold or trade of the day, as the board lists it. */
export type Decided = NonNullable<Board['decisions']>[number]

/**
 * The latest hold or trade on a market: the last the server lists for it, as the engine lists them in the order they were recorded, oldest first
 * (premarket/review/board.py `read_decisions`). Two recorded in the same second, or one whose time could not be read, are still in that order.
 * Null when the market has none, or when the server could not read the list.
 */
export function latestDecision(decisions: Board['decisions'], mic: string): Decided | null {
  if (decisions === null) return null
  return decisions.findLast((one) => one.market === mic) ?? null
}

/** The decision in words, under the market's status: "Held · Tom Baker, 21:40", or "Trade · ..."; the time is the server's record, in UTC. */
export function decidedWords({ decision, by, recorded_at: recorded }: Decided): string {
  const what = decision === 'hold' ? 'Held' : decision === 'trade' ? 'Trade' : 'Decided'
  return `${what} · ${by ?? NOT_RECORDED}, ${hhmm(recorded)}`
}
