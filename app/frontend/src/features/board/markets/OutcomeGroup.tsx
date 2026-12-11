import { StatePill } from '@shared/components/Pills'
import { CheckName } from '../checks/CheckName'
import type { OpenedCell } from '../checks/opened'
import type { MatrixCell, MatrixRow, OverviewMatrix, StateCount } from '../types'
import { outcomeWords } from './outcomeWords'

/** The checks of the table that have this outcome in this region's cell, in the table's order. A check with no row in the region is not among them. */
function checksWith(matrix: OverviewMatrix, region: string, state: string): { row: MatrixRow; cell: MatrixCell }[] {
  return matrix.rows.flatMap((row) => {
    const cell = row.cells.find((one) => one.region === region)
    return cell !== undefined && cell.counts.some((one) => one.state === state && one.count > 0) ? [{ row, cell }] : []
  })
}

interface OutcomeGroupProps {
  region: string
  outcome: StateCount
  matrix: OverviewMatrix
  onOpen: (opened: OpenedCell) => void
}

/**
 * One outcome of a region, with the count the server gave, and the checks of the table that have it there, each a button that opens its result. When the
 * table lists none of them, it says so: no row is made up to match the count.
 */
export function OutcomeGroup({ region, outcome, matrix, onOpen }: OutcomeGroupProps) {
  const checks = checksWith(matrix, region, outcome.state)
  return (
    <div role="group" aria-label={outcomeWords(outcome.state, outcome.count)} className="dx-outcome-group">
      <h4><StatePill state={outcome.state} count={outcome.count} /></h4>
      {checks.length === 0
        ? <p className="dx-none">The checks table lists none of them.</p>
        : (
          <ul>
            {checks.map(({ row, cell }) => (
              <li key={row.check}>
                <button type="button" className="dx-region-check" onClick={() => onOpen({ row, cell })}>
                  <CheckName row={row} />
                  <span>{cell.line}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
    </div>
  )
}
