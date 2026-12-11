// The checks table of the practice morning, as GET /overview gives it: the rows of two checks, each with a cell for each region.
import type { BoardBlocker, Overview } from '../types'
import { aBlocker, newYorkBlocker } from './blockers'

export type StateCounts = [string, number][]
export const counts = (...pairs: StateCounts) => pairs.map(([state, count]) => ({ state, count }))

type MatrixCell = NonNullable<Overview['matrix']>['rows'][number]['cells'][number]

/** What the server says carries and stops the items of a cell: a draft and a blocker for an item by its id, and the markets the cell stops, by mic. */
export interface Carried {
  drafts: Record<string, string>
  blockers: Record<string, BoardBlocker>
  stops: string[]
}

const NOTHING: Carried = { drafts: {}, blockers: {}, stops: [] }

/** A cell of the checks table: its items are listed in the order of `item_ids`, each with what carries it, as the server gives them. */
export const aCell = (region: string, states: StateCounts, line: string | null, ids: string[], carried: Carried = NOTHING): MatrixCell => ({
  region,
  counts: counts(...states),
  line,
  item_ids: ids,
  items: ids.map((id) => ({ item_id: id, draft: carried.drafts[id] ?? null, blocker: carried.blockers[id] ?? null })),
  stops: carried.stops,
})

/** The EU alert: its draft is the one written to Platform Support, its blocker stands on London, and it stops London. */
const LONDON_STOPPED: Carried = { drafts: { '5:XLON_MD_Primary': 'Platform Support.md' }, blockers: { '5:XLON_MD_Primary': aBlocker() }, stops: ['XLON'] }
/** The US alert: no draft carries it, its blocker stands on New York, and it stops New York. */
const NEW_YORK_STOPPED: Carried = { drafts: {}, blockers: { '5:ENG-003': newYorkBlocker() }, stops: ['XNAS'] }

/** The checks table; what carries and stops the EU alert is `euAlert`, as the server gives it, unless a test says another. */
export const aMatrix = (euAlert: Carried = LONDON_STOPPED): NonNullable<Overview['matrix']> => ({
  totals: '33 results · 14 discrepancies · 3 missing evidence · 4 not yet due',
  regions: ['EU', 'US', 'APAC'],
  rows: [
    {
      check: '1',
      name: 'Close prices',
      cells: [
        aCell('EU', [['discrepancy', 1]], 'BARC.L: Reuters 301.60, others 301.55', ['1:BARC.L']),
        aCell('US', [['missing_evidence', 1]], 'AAPL.OQ: no Reuters close', ['1:AAPL.OQ']),
        aCell('APAC', [['discrepancy', 1]], '7203.T: Reuters 2895.0, others 2895.5', ['1:7203.T']),
      ],
    },
    {
      check: '5',
      name: 'Admiral alerts',
      cells: [
        aCell('EU', [['discrepancy', 1]], 'XLON_MD_Primary, Critical, 07:42', ['5:XLON_MD_Primary'], euAlert),
        aCell('US', [['not_yet_due', 1]], 'ENG-003, Critical, 07:28. Counts from 14:30', ['5:ENG-003'], NEW_YORK_STOPPED),
        aCell('APAC', [], null, []),
      ],
    },
  ],
})
