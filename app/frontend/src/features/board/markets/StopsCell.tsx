import type { BoardMarket } from '../types'

/** What stops a market, for its row: the first blocker the board lists, whole, and how many more stand after it. A blocker that only needs a look says so. */
export function StopsCell({ market }: { market: BoardMarket }) {
  const [first, ...more] = market.blockers
  if (first === undefined) return <>No blocker listed</>
  return (
    <>
      {!first.blocks && <><b>Needs a look</b>{' '}</>}
      {first.text}
      {more.length > 0 && <span className="dx-meta"> and {more.length} more</span>}
    </>
  )
}
