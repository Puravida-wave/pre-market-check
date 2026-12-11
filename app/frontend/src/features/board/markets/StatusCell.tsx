import type { Board, BoardMarket } from '../types'
import { decidedWords, latestDecision } from './latestDecision'
import { StatusMark } from './StatusMark'

/** A market's status, and under it the latest hold or trade on it when the board lists one: "Held · Tom Baker, 21:40". */
export function StatusCell({ market, decisions }: { market: BoardMarket; decisions: Board['decisions'] }) {
  const decided = latestDecision(decisions, market.mic)
  return (
    <>
      <StatusMark status={market.status} />
      {decided !== null && <span className="dx-decided">{decidedWords(decided)}</span>}
    </>
  )
}
