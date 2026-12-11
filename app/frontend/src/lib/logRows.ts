import { dateUtc, timeUtc } from '@shared/lib/format'
import type { LogRow, RowDetail, RowKind } from '../api/logs'
import type { StepWho } from '../api/pipeline'

/** The mark of a row: the server says who did it as code, ai or person, and the page's one mark for each is Code, AI or Person. */
export const MARK_OF: Record<RowKind, StepWho> = { code: 'code', ai: 'agent', person: 'person' }

/** The time of a row as the table shows it, HH:MM:SS in UTC, or null when the row has no time. The time is the server's: the page reads none of its own. */
export function rowTime(at: string | null): string | null {
  const shown = timeUtc(at).replace(/Z$/, '')
  return shown === '' ? null : shown
}

/** The UTC dates the rows with a time are of, each once, the earliest first. A row with no time is of none. */
export const datesOf = (rows: readonly Pick<LogRow, 'at'>[]): string[] => (
  [...new Set(rows.map((row) => dateUtc(row.at)).filter((date) => date !== ''))].sort()
)

/** The time of a row, with its date before it when the rows are of more than one date ("2026-12-03 15:57:12"), so 15:57 on the 3rd is not taken for today. */
export function rowWhen(at: string | null, dated: boolean): string | null {
  const time = rowTime(at)
  return time === null || !dated ? time : `${dateUtc(at)} ${time}`
}

/** One text of what a row recorded about itself, or null when the server gave no detail or left that part out. */
export const detailWords = (row: LogRow, part: Exclude<keyof RowDetail, 'read'>): string | null => (row.detail === null ? null : row.detail[part])

/** What the row read, as it arrived, or null when the server recorded none. */
export const readOf = (row: LogRow): unknown => (row.detail === null ? null : row.detail.read)
