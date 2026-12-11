import { useMorning } from '../../../api/morning'
import { Modal } from '../../../components/Modal'
import type { BoardMarket } from '../types'
import { HoldButtons } from './HoldButtons'
import type { HoldOrTrade } from './HoldChoice'
import type { OpenedCell } from './opened'
import { ResultItem } from './ResultItem'
import './checks.css'

interface ResultDialogProps {
  opened: OpenedCell | null
  markets: readonly BoardMarket[]
  onChoose: (market: BoardMarket, decision: HoldOrTrade) => void
  onClose: () => void
}

/**
 * One result of the procedure, opened from its cell: each item the cell lists, with the rows it rests on, its owner and next step, the AI's note with
 * what code checked of it, and the draft that carries it; then Hold or Trade for each market the cell says it stops, in the cell's order. The draft, the
 * blocker and the markets are the cell's own, as the server gave them: nothing is joined here. A row opens its file at that line, after this closes.
 */
export function ResultDialog({ opened, markets, onChoose, onClose }: ResultDialogProps) {
  const morning = useMorning()
  return (
    <Modal open={opened !== null} onClose={onClose} title={opened === null ? '' : `${opened.row.name} · ${opened.cell.region}`}>
      {opened !== null && (
        <div className="dx-result">
          {morning.data === undefined
            ? <p className="dx-none">The morning is being read: the items come when it is.</p>
            : opened.cell.items.map((carried) => <ResultItem key={carried.item_id} carried={carried} morning={morning.data} beforeFile={onClose} />)}
          {opened.cell.stops.flatMap((mic) => markets.filter((market) => market.mic === mic)).map((market) => (
            <HoldButtons key={market.mic} market={market} onChoose={(decision) => onChoose(market, decision)} beforeWho={onClose} />
          ))}
        </div>
      )}
    </Modal>
  )
}
