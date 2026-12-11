import { Unread } from '../../../components/Unread'
import type { OpenedCell } from '../checks/opened'
import { useOpenResult } from '../checks/ResultsHost'
import type { Overview } from '../types'
import type { MarketRow } from './marketRows'
import { OutcomeGroup } from './OutcomeGroup'

/**
 * The checks behind a market: those of the region the overview lists it in, under the outcomes of its counts and in their order, from the checks table.
 * A check opens its result for this region's cell in the dialog every result opens in, after the panel is closed: nothing opens inside what opened. What
 * the server could not read is said in its place, in its own sentence, and a market the overview lists in no region says that, and shows no check.
 */
export function MarketChecks({ row, overview, onClose }: { row: MarketRow; overview: Overview; onClose: () => void }) {
  const openResult = useOpenResult()
  const { region } = row
  const { matrix, problems } = overview
  if (overview.regions === null) return <Unread part="regions" problems={problems} />
  if (region === null) return <p className="dx-none">The overview lists no region for {row.market.name}, so it shows none of its checks.</p>
  if (matrix === null) return <Unread part="matrix" problems={problems} />
  const open = (opened: OpenedCell) => {
    onClose()
    openResult(opened)
  }
  return (
    <section className="dx-region-checks" aria-label={`The checks of ${region.region}`}>
      <h3>Checks of {region.region}</h3>
      {region.counts.filter((one) => one.count > 0).map((one) => (
        <OutcomeGroup key={one.state} region={region.region} outcome={one} matrix={matrix} onOpen={open} />
      ))}
    </section>
  )
}
