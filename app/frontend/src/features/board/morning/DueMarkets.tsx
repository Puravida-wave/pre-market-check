import type { BoardMarket } from '../types'
import { useSelectMarket } from '../checks/ResultsHost'

/** The markets a hold or trade waits for, one row each; a press on a market opens its panel, where Hold and Trade are. */
export function DueMarkets({ markets }: { markets: readonly BoardMarket[] }) {
  const select = useSelectMarket()
  return (
    <table className="dx-table dx-step-markets" aria-label="Markets to hold or trade">
      <tbody>
        {markets.map((market) => (
          <tr key={market.mic}>
            <th scope="row">
              <button type="button" className="dx-row-open" aria-label={`Open ${market.name}`} onClick={() => select(market.mic)}>{market.name}</button>
            </th>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
