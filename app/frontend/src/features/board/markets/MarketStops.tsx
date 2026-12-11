import { useId } from 'react'
import type { BoardMarket } from '../types'
import { BlockerLine } from './BlockerLine'

/**
 * What stands in the way of a market, each blocker as the board lists it, the ones that stop it first as the server ordered them. A market with none
 * says so in words, and is never left blank.
 */
export function MarketStops({ market, day, onClose }: { market: BoardMarket; day: string; onClose: () => void }) {
  const id = useId()
  if (market.blockers.length === 0) return <p className="dx-none">No blocker is listed for {market.name}.</p>
  return (
    <section className="dx-market-stops" aria-labelledby={id}>
      <h3 id={id}>What stops {market.name}</h3>
      <ul>
        {market.blockers.map((blocker) => <li key={blocker.item}><BlockerLine blocker={blocker} day={day} beforeFile={onClose} /></li>)}
      </ul>
    </section>
  )
}
