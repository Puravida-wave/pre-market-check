import type { MatrixCell, MatrixRow } from '../types'

/** A cell a person opened: the check's row and the region's cell. */
export interface OpenedCell {
  row: MatrixRow
  cell: MatrixCell
}
