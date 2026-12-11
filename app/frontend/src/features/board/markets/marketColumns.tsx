import { hhmm } from '@shared/lib/clock'
import type { TableColumn } from '../../../components/DataTable'
import type { MarketRow } from './marketRows'
import type { Board } from '../types'
import { StatusCell } from './StatusCell'
import { StopsCell } from './StopsCell'

/**
 * The columns of the markets table: the market, when it opens, its status, what stops it, who owns that and the next step. Each is the board's or the
 * overview's own, from the first blocker the board lists. The market's name is the one control of the row, stretched over the whole row: it opens the
 * market (`select`). Under a status stands the market's latest hold or trade, as the board lists it, so that a market that was decided looks decided.
 */
export const marketColumns = (select: (mic: string) => void, decisions: Board['decisions']): TableColumn<MarketRow>[] => [
  {
    head: 'Market',
    names: true,
    cell: ({ market }) => <button type="button" className="dx-row-open dx-row-stretch" onClick={() => select(market.mic)}>{market.name}</button>,
  },
  { head: 'Opens (UTC)', oneLine: true, cell: ({ opens }) => (opens === null ? 'not given' : hhmm(opens)) },
  { head: 'Status', oneLine: true, cell: ({ market }) => <StatusCell market={market} decisions={decisions} /> },
  { head: 'What stops it', cell: ({ market }) => <StopsCell market={market} /> },
  { head: 'Owner', cell: ({ market }) => market.blockers[0]?.owner },
  { head: 'Next step', cell: ({ market }) => market.blockers[0]?.next_step },
]
