import type { LogRow } from '../../api/logs'
import { Said } from '../../components/Said'
import { WhoMark } from '../../components/WhoMark'
import { MARK_OF, rowWhen } from '../../lib/logRows'
import { ResultChip } from './ResultChip'
import { stepWords } from './rowWords'

interface LogRowLineProps {
  row: LogRow
  /** Whether the row is the selected one: the Logs screen selects a row and keeps it. */
  selected: boolean
  /** The rows are of more than one date: each time says its date. */
  dated: boolean
  onSelect: (n: number) => void
}

/**
 * One row of the log: its time, its step, who did it, what happened, its result and its reference. The sentence is the one button of the row, and it
 * stretches over the whole row, so the keyboard and the pointer both select it. A part the server did not record says so.
 */
export function LogRowLine({ row, selected, dated, onSelect }: LogRowLineProps) {
  return (
    <tr className="dx-lg-row" data-selected={selected || undefined} data-blocked={row.blocked || undefined}>
      <td className="dx-lg-mono"><Said words={rowWhen(row.at, dated)} /></td>
      <td><Said words={stepWords(row.step)} /></td>
      <td><WhoMark who={MARK_OF[row.kind]} /></td>
      <td><button type="button" className="dx-lg-pick" aria-pressed={selected} onClick={() => onSelect(row.n)}>{row.text}</button></td>
      <td><ResultChip result={row.result} /></td>
      <td className="dx-lg-mono"><Said words={row.reference} /></td>
    </tr>
  )
}
