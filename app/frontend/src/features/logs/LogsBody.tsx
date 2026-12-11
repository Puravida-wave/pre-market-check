import { useState } from 'react'
import type { LogRow } from '../../api/logs'
import { LooseProblems } from '../../components/LooseProblems'
import { datesOf } from '../../lib/logRows'
import type { Problem } from '../../lib/problems'
import { LogFilters } from './LogFilters'
import { LogTable } from './LogTable'
import { narrowRows, type Filter } from './narrow'
import { RowPanel } from './RowPanel'

/**
 * The parts of the answer that this screen says in a place of their own. The log has none, so whatever the server could not read is said at the top,
 * in its own sentence: a part that is not in the table is never taken for one that was empty.
 */
const PARTS_SAID_IN_PLACE: readonly string[] = []

interface LogsBodyProps {
  rows: readonly LogRow[]
  problems: readonly Problem[]
  /** The day the rows are of, to open the file a row was read from. Not known until the page has read the day's pipeline. */
  day: string | undefined
}

/**
 * The day's log as one table and the panel of the row that was clicked. The buttons and the search narrow the rows the server gave, and a row that is
 * narrowed away is no longer selected. The page sorts nothing, joins nothing and decides no row's group. The selection is the row's number, so it
 * stays with the row while the log is read again and rows are added.
 */
export function LogsBody({ rows, problems, day }: LogsBodyProps) {
  const [filter, setFilter] = useState<Filter>('all')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState<number | null>(null)
  const shown = narrowRows(rows, filter, query)
  const open = shown.find((row) => row.n === selected) ?? null
  const dates = datesOf(rows)
  return (
    <>
      <LooseProblems problems={problems} shown={PARTS_SAID_IN_PLACE} />
      <LogFilters filter={filter} onFilter={setFilter} query={query} onQuery={setQuery} shown={shown.length} given={rows.length} />
      <div className="dx-lg-columns">
        <LogTable key={`${filter}|${query}`} rows={shown} selected={selected} dates={dates} onSelect={setSelected} />
        <RowPanel row={open} day={day} dated={dates.length > 1} />
      </div>
    </>
  )
}
