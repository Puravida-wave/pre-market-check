import { fireEvent, screen, within } from '@testing-library/react'
import { part } from '../../../test/parts'
import { main } from '../../../test/screen'

export const LABEL = 'Lowest share of a borrow request you accept'
export const KEY = 'borrow.min_approval_ratio'
export const SET = 'PUT /api/settings'
export const REFUSAL = 'Only the AOMC analyst may set a limit.'
export const refusing = (status: number, code: string, message: string) => ({ status, json: { error: { code, message } } })

/** Press Set from the keyboard, as a person who tabs to it does: the button has the focus when the dialog opens. */
export async function change(): Promise<void> {
  const set = await main().findByRole('button', { name: `Set ${LABEL}` })
  set.focus()
  fireEvent.click(set)
}
export const form = () => within(screen.getByRole('form', { name: `Change: ${LABEL}` }))
export const typeIn = (value: string, why = ''): void => {
  fireEvent.change(form().getByLabelText('New value'), { target: { value } })
  if (why) fireEvent.change(form().getByLabelText('Why (optional)'), { target: { value: why } })
}
export const fill = (value: string, why = ''): void => {
  typeIn(value, why)
  fireEvent.click(form().getByRole('button', { name: 'Review the change' }))
}
export const setIt = () => fireEvent.click(form().getByRole('button', { name: 'Set it under my name' }))
export const saidSet = () => part('The limits').getByRole('status').textContent
