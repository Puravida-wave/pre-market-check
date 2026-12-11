import type { LogRow } from '../../api/logs'
import { readOf } from '../../lib/logRows'
import { PanelActions } from './PanelActions'
import { PanelFields } from './PanelFields'
import { PanelRead } from './PanelRead'
import { RowChips } from './RowChips'

interface RowFactsProps {
  row: LogRow
  day: string | undefined
  /** The rows are of more than one date: the time says its date. */
  dated: boolean
}

/** What the Logs screen's panel says of one row, under its title: who did it, its step and its result, the box of fields, what it read, and the buttons. */
export function RowFacts({ row, day, dated }: RowFactsProps) {
  return (
    <>
      <RowChips row={row} />
      <PanelFields row={row} dated={dated} />
      <PanelRead read={readOf(row)} />
      <PanelActions row={row} day={day} />
    </>
  )
}
