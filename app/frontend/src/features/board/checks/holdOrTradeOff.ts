import { LOST_SERVER } from '../../../lib/decisionWords'
import type { BoardMarket } from '../types'

interface HoldOrTradeState {
  allowed: boolean
  /** The sentence for a role that may not decide: who may, and who this person is saved as. */
  notAllowed: string
  market: Pick<BoardMarket, 'name' | 'status' | 'decidable'>
  /** The page has lost the server. */
  lost: boolean
}

/** Why a market cannot be decided, worded by its status. Null when the server says it can be: the page never repeats the rule. */
function notDecidable(market: HoldOrTradeState['market']): string | null {
  if (market.decidable) return null
  if (market.status === 'closed') return `${market.name} is closed, so there is nothing to hold or trade.`
  if (market.status === 'not_due_yet') return `${market.name} is not due yet, so there is nothing to hold or trade yet.`
  return `${market.name} cannot be held or traded now.`
}

/**
 * Why hold or trade is off, in words, or null when it is on. The role comes first, then whether the server says the market can be decided now, then
 * the server itself.
 */
export function holdOrTradeOff({ allowed, notAllowed, market, lost }: HoldOrTradeState): string | null {
  if (!allowed) return notAllowed
  const closed = notDecidable(market)
  if (closed !== null) return closed
  return lost ? LOST_SERVER : null
}
