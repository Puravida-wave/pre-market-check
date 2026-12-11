import { dateUtc, longDate } from '@shared/lib/format'
import type { Entry } from '../../../api/live'

/** An entry, the title of its process when it is the first line of that process after another, and the date when it is the first line of that date. */
export interface Row {
  entry: Entry
  title: string | null
  /** The date in words ("Tuesday 8 December 2026"), on the first line that has a date and on the first line of each date after it. */
  date: string | null
}

/**
 * Each entry with the title of its process where the process changes: the first line of a process, and the first line after a line of another process or
 * of none. A line of the same process as the one before carries none. A process whose title nobody gives has none: the page invents no name. Each entry
 * too with the date where the date changes (the UTC day of its time, as the time is said): the first line that has a date, and then each line of another
 * date. A line with no time is of no date: it starts none and ends none, so the date above it stands. The note of the lines let go stands between lines
 * and changes nothing.
 */
export function rowsOf(entries: readonly Entry[], titleOf: (process: string) => string | null): Row[] {
  let before: string | null = null
  let said = ''
  return entries.map((entry) => {
    if (entry.kind !== 'line') return { entry, title: null, date: null }
    const { process, at } = entry.line
    const day = dateUtc(at)
    const title = process !== null && process !== before ? titleOf(process) : null
    const date = day !== '' && day !== said ? longDate(day) : null
    before = process
    if (day !== '') said = day
    return { entry, title, date }
  })
}
