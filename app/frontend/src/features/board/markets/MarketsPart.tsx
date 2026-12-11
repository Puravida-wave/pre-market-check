import { DataTable } from '../../../components/DataTable'
import { Part } from '../../../components/Part'
import { Unread } from '../../../components/Unread'
import { useSelectedMarket, useSelectMarket } from '../checks/ResultsHost'
import type { Board, Overview } from '../types'
import { marketColumns } from './marketColumns'
import { MarketPanel } from './MarketPanel'
import { marketRows } from './marketRows'

/**
 * Every market of the board in one table, in the order they open: when it opens, its status, what stops it, whose it is and the next step. A press on a
 * row opens that market in the panel on the right, with what stops it, Hold or Trade and the checks behind it. Each market has its panel, which
 * follows the board while the server sends it again and goes with its market. When the overview could not be read, the markets are still all here,
 * with no open time, and the server's own sentence stands over the table.
 */
export function MarketsPart({ board, overview }: { board: Board; overview: Overview }) {
  const selected = useSelectedMarket()
  const setSelected = useSelectMarket()
  const rows = marketRows(board.markets, overview.regions)
  return (
    <Part title="Markets" note="In the order they open. Press a market to read what stops it and to hold or trade it.">
      {overview.regions === null && <Unread part="regions" problems={overview.problems} />}
      {rows.length === 0
        ? <p className="dx-none">The board lists no market.</p>
        : <DataTable rows={rows} columns={marketColumns(setSelected, board.decisions)} keyOf={({ market }) => market.mic} />}
      {rows.map((row) => (
        <MarketPanel key={row.market.mic} row={row} open={row.market.mic === selected} overview={overview} onClose={() => setSelected(null)} />
      ))}
    </Part>
  )
}
