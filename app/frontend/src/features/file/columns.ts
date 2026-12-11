import { uniqueKeys } from '../../lib/rowKeys'

export interface Column {
  /** A key that is the same for the same column each time: its name, and for a name that comes again, its name and which time. */
  key: string
  name: string
  /** Where the column stands in the row. */
  at: number
}

/** The columns of a file, each with a key of its own, because a file may name two columns alike. */
export function columnsOf(header: readonly string[]): Column[] {
  const keys = uniqueKeys(header)
  return header.map((name, at) => ({ key: keys[at] ?? name, name, at }))
}
