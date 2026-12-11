import type { Schema } from '../../api/types'

// The answers of GET /overview and GET /board by the names of the server's document. A part of an answer is named from the answer it is in, so that the
// document stays the one place a shape is written.

export type Overview = Schema<'Overview'>
export type OverviewRegion = NonNullable<Overview['regions']>[number]
export type RegionMarket = OverviewRegion['markets'][number]
export type StateCount = OverviewRegion['counts'][number]
export type OverviewClock = NonNullable<Overview['clock']>
export type ClockLane = OverviewClock['lanes'][number]
export type ClockCapture = ClockLane['captures'][number]
export type ClockReport = NonNullable<OverviewClock['markets']>[number]
export type OverviewMatrix = NonNullable<Overview['matrix']>
export type MatrixRow = OverviewMatrix['rows'][number]
export type MatrixCell = MatrixRow['cells'][number]
export type MatrixItem = MatrixCell['items'][number]
export type Problem = Overview['problems'][number]

export type Board = Schema<'Board'>
export type BoardMarket = Board['markets'][number]
export type BoardBlocker = BoardMarket['blockers'][number]
