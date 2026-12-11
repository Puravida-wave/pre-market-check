import type { LogRow } from '../../api/logs'
import { WhoMark } from '../../components/WhoMark'
import { MARK_OF } from '../../lib/logRows'
import { ResultChip } from './ResultChip'
import { stepChipWords } from './rowWords'

/** Who did a row, its step and its result, side by side and apart in words: the mark first, then "Step 04 · Run checks", then the result. */
export function RowChips({ row }: { row: LogRow }) {
  return (
    <div className="dx-lg-chips">
      <WhoMark who={MARK_OF[row.kind]} />{' '}
      {row.step !== null && <><span className="dx-lg-step">{stepChipWords(row.step)}</span>{' '}</>}
      <ResultChip result={row.result} />
    </div>
  )
}
