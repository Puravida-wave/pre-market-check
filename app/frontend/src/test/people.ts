import { fireEvent, screen, within } from '@testing-library/react'
import type { Person } from '../api/meta'
import { aDeskAnswer } from '../features/who/test/answers'
import { ROLES } from './meta'

/** What the desk answers when a person says who they are: the page saves the name with PUT /desk. */
export const SAVES_WHO = { 'PUT /api/desk': { json: aDeskAnswer() } }

/**
 * Say who you are, as this saved person: the name typed on the form, the role the desk saved for it. Resolves when the bar says who it is. The form is
 * waited for as a person waits: it has its fields once the desk has been read.
 */
export async function iAmThe(person: Person): Promise<void> {
  fireEvent.click(await screen.findByRole('button', { name: 'Say who you are' }))
  const form = within(await screen.findByRole('dialog', { name: 'Say who you are' }))
  fireEvent.change(await form.findByLabelText('Your name'), { target: { value: person.name } })
  fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
  await screen.findByRole('button', { name: `${person.name}, ${ROLES[person.role]?.label}. Change who you are` })
}
