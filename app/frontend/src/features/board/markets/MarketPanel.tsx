import { hhmm } from '@shared/lib/clock'
import { DetailPanel } from '../../../components/DetailPanel'
import { NoteBox } from '../../../components/NoteBox'
import { HoldButtons } from '../checks/HoldButtons'
import { useChoose } from '../checks/ResultsHost'
import type { Overview } from '../types'
import { MarketChecks } from './MarketChecks'
import type { MarketRow } from './marketRows'
import { MarketStops } from './MarketStops'
import { StatusMark } from './StatusMark'
import './markets.css'

interface MarketPanelProps {
  row: MarketRow
  open: boolean
  overview: Overview
  onClose: () => void
}

/** When a market opens, in words, as the overview gives it. */
const opensWords = (opens: string | null): string => (opens === null ? 'Open time not given' : `Opens ${hhmm(opens)} UTC`)

/**
 * A market in the panel on the right: its status and when it opens, what stops it, Hold or Trade under the person's own name, and the checks of its
 * region behind it. Hold or Trade closes the panel first and asks in its own dialog, and so do a file and a result: nothing opens inside what opened.
 */
export function MarketPanel({ row, open, overview, onClose }: MarketPanelProps) {
  const choose = useChoose()
  return (
    <DetailPanel open={open} title={row.market.name} onClose={onClose}>
      {open && (
        <>
          <p className="dx-market-line"><StatusMark status={row.market.status} /> <span>{opensWords(row.opens)}</span></p>
          <MarketStops market={row.market} day={overview.day} onClose={onClose} />
          <HoldButtons market={row.market} onChoose={(decision) => { onClose(); choose(row.market, decision) }} beforeWho={onClose} />
          <MarketChecks row={row} overview={overview} onClose={onClose} />
          <NoteBox about={{ kind: 'market', id: row.market.mic }} />
        </>
      )}
    </DetailPanel>
  )
}
