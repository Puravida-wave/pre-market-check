import { fireEvent, screen, within } from '@testing-library/react'

/** The main area of the page, which is where a screen is drawn. */
export const main = () => within(screen.getByRole('main'))

/** A part of the screen, found by its name. */
export const part = (name: string) => within(main().getByRole('region', { name }))

/** The rows of a table of a part (the first, or the one at `at`), the heading row left out. */
export const rowsOf = (card: ReturnType<typeof part>, at = 0) => {
  const table = card.getAllByRole('table')[at]
  if (table === undefined) throw new Error('The part has no such table.')
  return within(table).getAllByRole('row').slice(1)
}

/** How many times the page asked for this, exactly as it was asked (`GET /api/logs`, no query: the screen asks for no day). */
type Asked = { server: { asked: () => string[] } }
export const timesAsked = (page: Asked, request: string): number => page.server.asked().filter((asked) => asked === request).length

/** The one sentence a screen starts with, which answers its question. Empty until the screen has read what it needs. */
export const answer = (): string => screen.getByRole('main').querySelector('[data-first-answer]')?.textContent ?? ''

/** Press the button of the screen that has this name. */
export const press = (name: string | RegExp): void => {
  fireEvent.click(main().getByRole('button', { name }))
}

/**
 * Start a tool as a person does: press its button on the screen, give a name in the dialog it opens, and press the dialog's main button (`action`, the
 * button's own words when not given). The dialog closes, and what the server answered is the line under the strip.
 */
export async function startTool(button: string, { action = button, by = 'Ana Ruiz' }: { action?: string; by?: string } = {}): Promise<void> {
  fireEvent.click(await main().findByRole('button', { name: button }))
  const dialog = within(await screen.findByRole('dialog'))
  fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: by } })
  fireEvent.click(dialog.getByRole('button', { name: action }))
}
