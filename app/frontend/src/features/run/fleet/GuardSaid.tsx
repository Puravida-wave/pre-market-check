import type { LogRow } from '../../../api/logs'
import { RefusedMark } from '../../../components/RefusedMark'
import { Said } from '../../../components/Said'
import { detailWords } from '../../../lib/logRows'

/** What the guard said of a row, as the server gave it. A call it refused says so first, in words: the table does not mark it by its look alone. */
export function GuardSaid({ row }: { row: LogRow }) {
  return row.blocked
    ? <><RefusedMark />{' '}<Said words={detailWords(row, 'guard')} /></>
    : <Said words={detailWords(row, 'guard')} />
}
