import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { nameBox, SAY_WHO } from '../features/who/test/askPage'
import { aDeskAnswer } from '../features/who/test/answers'
import type { Deciding } from '../lib/useDecision'
import { aMeta } from '../test/meta'
import { pageOver } from '../test/page'
import { DecisionForm } from './DecisionForm'

const deciding: Deciding = { sending: false, refusal: null, unavailable: undefined, send: () => Promise.resolve(true), close: () => undefined }

/** The form of a decision drawn on its own, with no dialog of its own, as a note in the result of a check is drawn: inside a dialog that is not its own. */
function drawn() {
  const page = pageOver({ 'GET /api/meta': { json: aMeta() }, 'PUT /api/desk': { json: aDeskAnswer() } })
  render(<DecisionForm action="Add the note" tone="primary" decision={deciding}><p>A note on an item.</p></DecisionForm>, { wrapper: page.wrapper })
  return page
}

describe('the form of a decision asks the name through the shared piece, wherever it is drawn', () => {
  it('says what the desk says of the name, and offers Say who you are in its own place and comes back with the name said, with no dialog opened', async () => {
    drawn()
    expect(await screen.findByText('Nobody has said who they are, so no role can go on the record.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    expect(screen.queryByRole('button', { name: 'Add the note' })).toBeNull()
    fireEvent.change(nameBox(who), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(who.getByRole('button', { name: 'Save who I am' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: SAY_WHO })).toBeNull())
    expect(nameBox(within(document.body))).toHaveProperty('value', 'Ana Ruiz')
    expect(await screen.findByText('Ana Ruiz is saved at the desk as AOMC analyst.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Add the note' })).toBeTruthy()
    expect(document.querySelectorAll('dialog[open]')).toHaveLength(0)
  })
})
