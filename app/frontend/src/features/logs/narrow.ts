import type { LogRow, RowGroup } from '../../api/logs'

/** A button of the row above the table: every row, a group the server names, or the rows the server marks as blocked. */
export type Filter = 'all' | RowGroup | 'blocked'

/** The six buttons, in the order the design has them. */
export const FILTERS: readonly { id: Filter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'reads', label: 'Reads' },
  { id: 'checks', label: 'Checks' },
  { id: 'ai', label: 'AI steps' },
  { id: 'blocked', label: 'Blocked' },
  { id: 'people', label: 'People' },
]

const isText = (value: string | null | undefined): value is string => typeof value === 'string'

/** What a person may search a row by: what happened, its reference, who did it, its step, its result and its target. */
const wordsOf = (row: LogRow): string[] => [row.text, row.reference, row.who, row.result, row.step?.name, row.detail?.target].filter(isText)

/** Whether a row answers to a button. The page decides no row's group: it asks the server's `group`, and `blocked` for the Blocked button. */
function answersTo(row: LogRow, filter: Filter): boolean {
  if (filter === 'all') return true
  return filter === 'blocked' ? row.blocked : row.group === filter
}

/**
 * The rows a button and a search leave, in the order the server gave them. The search looks only at the rows the server gave, in the words each
 * holds, without regard to capitals.
 */
export function narrowRows(rows: readonly LogRow[], filter: Filter, query: string): LogRow[] {
  const wanted = query.trim().toLowerCase()
  return rows.filter((row) => answersTo(row, filter) && (wanted === '' || wordsOf(row).some((words) => words.toLowerCase().includes(wanted))))
}
