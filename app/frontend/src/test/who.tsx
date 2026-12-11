import { fireEvent, screen, within } from '@testing-library/react'

/** The form where a person says who they are, once the dialog is open. */
export const whoForm = () => within(screen.getByRole('dialog', { name: 'Say who you are' }))

/** Press the bar's button and type a name into the form that opens. The role is left to the desk's list unless the test chooses one. */
export async function openWhoForm(name?: string) {
  fireEvent.click(await screen.findByRole('button', { name: 'Say who you are' }))
  const form = within(await screen.findByRole('dialog', { name: 'Say who you are' }))
  if (name !== undefined) fireEvent.change(form.getByLabelText('Your name'), { target: { value: name } })
  return form
}

/** Say who you are, as a person at the page does: the name typed, the desk's saved role used, Save pressed. Resolves when the bar says who it is. */
export async function iAm(name: string, bar: string): Promise<void> {
  const form = await openWhoForm(name)
  fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
  await screen.findByRole('button', { name: bar })
}
