import { screen, within } from '@testing-library/react'

/** A headed part of a screen, found by its heading. */
export const part = (name: string) => within(screen.getByRole('region', { name }))

/** The item at this place (a negative one counts from the end), or a failure that says there is none: a test never reaches for a thing that is not there. */
export function nth<Item>(items: readonly Item[], at: number): Item {
  const item = items.at(at)
  if (item === undefined) throw new Error(`There is no item ${at} among ${items.length}.`)
  return item
}

/** The cells of a row, the row's own name (its first column) left out. */
export const cellsOf = (row: HTMLElement): string[] => within(row).getAllByRole('cell').map((cell) => cell.textContent ?? '')

/** Everything the screen says, as one line. */
export const screenWords = (): string => (screen.getByRole('main').textContent ?? '').replace(/\s+/g, ' ')

/** A dialog that is open, found by its title, once it has opened. */
export const dialogNamed = async (name: string) => within(await screen.findByRole('dialog', { name }))

/** What a panel on the right says, field by field: each label and the words under it, as the panel draws them. */
export const fieldsOf = (panel: { getAllByRole: (role: 'term') => HTMLElement[] }): Record<string, string | null | undefined> => Object.fromEntries(
  panel.getAllByRole('term').map((term) => [term.textContent, term.nextElementSibling?.textContent]),
)
