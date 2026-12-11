import type { CheckItem, Evidence, RunState } from '../../shared/api/types'

/** The checks of the engine, by the id its items carry. These never reach the screen. */
export const CHECK = { hours: '0', positions: '2', trades: '2b', borrow: '3', alerts: '5', instructions: '6b', engines: '10' } as const

export const itemsOf = (run: RunState | null, checkId: string): CheckItem[] => run?.checks.find((c) => c.check_id === checkId)?.items ?? []

export const itemOf = (run: RunState | null, itemId: string): CheckItem | undefined => (run?.checks ?? []).flatMap((c) => c.items).find((i) => i.item_id === itemId)

/** The thing an item is about, without the number of its check: "UBS" from "3:UBS". */
export const subjectOf = (item: CheckItem): string => item.item_id.replace(/^[^:]+:/, '')

/** Every row of one file that backs an item. */
export const rowsOf = (item: CheckItem | undefined, file: string): Evidence[] => (item?.evidence ?? []).filter((e) => e.file === file)

export const rowOf = (item: CheckItem | undefined, file: string): Evidence | undefined => rowsOf(item, file)[0]

/** A cell of a row by its column, whether the header is `Name` or `Group.Name`. An absent cell is the empty text. */
export function cellOf(row: Evidence | undefined, column: string): string {
  const fields = row?.fields ?? {}
  const key = Object.keys(fields).find((k) => k === column || k.endsWith(`.${column}`))
  return key === undefined ? '' : fields[key] ?? ''
}

/** A number in a cell, or null when the cell is empty or is not one. A blank is never a zero. */
export function numberIn(text: string): number | null {
  const t = text.trim()
  return t !== '' && /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : null
}

export const isOpen = (item: CheckItem): boolean => item.state === 'discrepancy' || item.state === 'missing_evidence' || item.state === 'technical_failure'
