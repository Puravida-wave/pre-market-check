import type { Board, BoardMarket } from '../types'

/**
 * The markets a hold or trade waits for: the ones the server says can be decided now (`decidable`) and that its list of holds and trades does not
 * name. Null when the server could not read that list: the page then cannot say which are decided, and never says that none wait.
 */
export function marketsDue({ markets, decisions }: Pick<Board, 'markets' | 'decisions'>): BoardMarket[] | null {
  if (decisions === null) return null
  const decided = new Set(decisions.map((decision) => decision.market))
  return markets.filter((market) => market.decidable && !decided.has(market.mic))
}
