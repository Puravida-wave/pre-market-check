import { within } from '@testing-library/react'
import { main } from './logsPage'

/** The History part of the screen. */
export const kept = () => within(main().getByRole('region', { name: 'History' }))

/** The rows of a table, the heading row left out. */
export const rowsOf = (table: HTMLElement) => within(table).getAllByRole('row').slice(1)

export const COUNTS = 0
export const LATEST = 1
export const tableAt = (at: number): HTMLElement => {
  const found = kept().getAllByRole('table')[at]
  if (found === undefined) throw new Error('The History part has no such table.')
  return found
}

export const SENTENCE = 'History intact: 60 rows.'
export const NEXT = { name: 'Next 25' }
