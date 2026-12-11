import type { MatrixRow } from '../types'

/** A check's name with the engine's name for it small beside it: how every list of the checks says one, in the table and in a region's panel. */
export function CheckName({ row }: { row: MatrixRow }) {
  return <span className="dx-check-name">{row.name}<small>{row.check}</small></span>
}
