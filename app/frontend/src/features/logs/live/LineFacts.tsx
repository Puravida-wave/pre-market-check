import type { LogRow } from '../../../api/logs'
import { DetailFields } from '../../../components/DetailFields'
import { readOf } from '../../../lib/logRows'
import { PanelActions } from '../PanelActions'
import { ReadFacts } from '../ReadFacts'
import { RowChips } from '../RowChips'
import { rowFields } from '../rowWords'
import '../logs.css'

interface LineFactsProps {
  row: LogRow
  day: string | undefined
  /** The rows are of more than one date: the time says its date. */
  dated: boolean
  /** Runs just before the row opens in its source, for a panel that must close first. */
  before: () => void
}

/**
 * What the panel of a line of the live log says of the row the day's log holds for it, under its title: who did it, its step and its result, the facts
 * in the layout the other panels use, what it read as the file and line with its fields, and the two buttons. The words are the server's; a part it did
 * not record says so. The styles are the Logs screen's own sheet, which a screen that does not load the Logs screen has no other way to have.
 */
export function LineFacts({ row, day, dated, before }: LineFactsProps) {
  return (
    <>
      <RowChips row={row} />
      <DetailFields fields={rowFields(row, dated)} />
      <ReadFacts read={readOf(row)} />
      <PanelActions row={row} day={day} before={before} />
    </>
  )
}
