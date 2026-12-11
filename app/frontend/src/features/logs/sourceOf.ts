import { isRecord } from '@shared/api/json'

/** A file of a day and a line of it, as a row names them. */
export interface RowSource {
  file: string
  line: number | null
}

/** A row the log says it read: its file, its line when it names one, and its fields as text, in the order they came. */
export interface CitedRow extends RowSource {
  fields: [string, string][]
}

/** The rows a read names: one record, or a list of them (a check item cites its rows as a list, each with its file, its line and its fields). */
const rowsOf = (read: unknown): unknown[] => (Array.isArray(read) ? read : [read])

const lineOf = (row: Record<string, unknown>): number | null => (typeof row.line === 'number' ? row.line : null)

/**
 * The file and line a row says it was read from, when what it read names them (`file` and `line`, as the run's evidence does): the first cited row that
 * names a file, when it cites a list. A row that names no file has no source to open: the page never works one out.
 */
export function sourceOf(read: unknown): RowSource | null {
  for (const row of rowsOf(read)) {
    if (isRecord(row) && typeof row.file === 'string') return { file: row.file, line: lineOf(row) }
  }
  return null
}

/** A field as text: the words as they came, and what is not words as its JSON. */
const textOf = (value: unknown): string => (typeof value === 'string' ? value : JSON.stringify(value))

function citedOne(row: unknown): CitedRow | null {
  if (!isRecord(row) || typeof row.file !== 'string') return null
  const fields = isRecord(row.fields) ? row.fields : Object.fromEntries(Object.entries(row).filter(([key]) => key !== 'file' && key !== 'line'))
  return { file: row.file, line: lineOf(row), fields: Object.entries(fields).map(([name, value]): [string, string] => [name, textOf(value)]) }
}

/**
 * What a row read, as the rows it cites, each with its file, its line and its fields: a list of them, or one. Null when what it read is not that (it
 * names no file, or only some of its entries do), so that the panel shows it as it arrived, and never a guess at it.
 */
export function citedRowsOf(read: unknown): CitedRow[] | null {
  const rows = rowsOf(read).map(citedOne)
  const cited = rows.filter((row): row is CitedRow => row !== null)
  return cited.length > 0 && cited.length === rows.length ? cited : null
}
