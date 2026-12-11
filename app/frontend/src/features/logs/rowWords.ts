import type { LogRow } from '../../api/logs'
import type { DetailField } from '../../components/DetailFields'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { detailWords, rowWhen } from '../../lib/logRows'
import type { CitedRow } from './sourceOf'

/** The number of a step as two digits, as the design writes it: 08. */
const twoDigits = (step: NonNullable<LogRow['step']>): string => String(step.n).padStart(2, '0')

/** The step of a row as the table says it: its number as two digits, then its name. A row that belongs to no step has none. */
export const stepWords = (step: LogRow['step']): string | null => (step === null ? null : `${twoDigits(step)} ${step.name}`)

/** What is said under the table when its rows are of more than one UTC date: the span, and that each time says its date. Nothing for one date or none. */
export function datesWords(dates: readonly string[]): string | null {
  const [first] = dates
  const last = dates.at(-1)
  return dates.length < 2 || first === undefined || last === undefined
    ? null
    : `These rows are of more than one date, ${first} to ${last}, so each time says its date. Times are UTC.`
}

/** The step of a row as the panel's chip says it: "Step 08 · Helpers investigate". */
export const stepChipWords = (step: NonNullable<LogRow['step']>): string => `Step ${twoDigits(step)} · ${step.name}`

const said = (words: string | null): string => (words === null || words === '' ? NOT_RECORDED : words)

/** What the panel says of a row, field by field, as the drawer lays fields out: each in the server's words, or that it is not recorded. */
export function rowFields(row: LogRow, dated: boolean): DetailField[] {
  return [
    { label: 'When', words: said(rowWhen(row.at, dated)) },
    { label: 'Who', words: said(row.who) },
    { label: 'Action', words: said(detailWords(row, 'action')) },
    { label: 'Target', words: said(detailWords(row, 'target')) },
    { label: 'Guard', words: said(detailWords(row, 'guard')) },
    { label: 'Receipt', words: said(detailWords(row, 'receipt')) },
    { label: 'Used in', words: said(detailWords(row, 'used_in')) },
  ]
}

/** Where a cited row is: its file and its line, "trading_hours.csv · line 6"; the file alone when the row names no line. */
export const citedWhere = ({ file, line }: Pick<CitedRow, 'file' | 'line'>): string => (line === null ? file : `${file} · line ${line}`)

/** The name of the table of a cited row's fields: "Fields of trading_hours.csv line 6". */
export const citedLabel = ({ file, line }: Pick<CitedRow, 'file' | 'line'>): string => (line === null ? `Fields of ${file}` : `Fields of ${file} line ${line}`)
