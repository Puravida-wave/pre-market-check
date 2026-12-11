import type { within } from '@testing-library/react'
import { screen } from '@testing-library/react'

/** The words of the button that takes a person to the form where they say who they are, in the bar and in a dialog that asks a name. */
export const SAY_WHO = 'Say who you are'

/** The dialogs that are open now: a page never has more than one. */
export const openDialogs = () => document.querySelectorAll('dialog[open]')

/**
 * The box of the name that a person can see. While a form hands its place to the form of who you are, it is kept under it, hidden, with its own box, so
 * that what was typed there is still there when the person comes back: the box to ask for is the one that is not hidden.
 */
export function nameBox(scope: ReturnType<typeof within>): HTMLInputElement {
  const boxes: HTMLElement[] = scope.getAllByLabelText('Your name')
  const shown = boxes.filter((box): box is HTMLInputElement => box instanceof HTMLInputElement && box.closest('[hidden]') === null)
  const [box, ...others] = shown
  if (box === undefined || others.length > 0) throw new Error(`A dialog shows one box of the name, and this one shows ${shown.length}.`)
  return box
}

/** Press Escape in the dialog that has this name. */
export const escape = (name: string) => screen.getByRole('dialog', { name }).dispatchEvent(new Event('cancel', { cancelable: true }))
