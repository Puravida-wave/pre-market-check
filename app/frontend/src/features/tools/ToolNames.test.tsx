import { fireEvent, render, screen, within } from '@testing-library/react'
import type { ReactElement } from 'react'
import { describe, expect, it } from 'vitest'
import { aControls } from '../../test/controls'
import { aMeta } from '../../test/meta'
import { pageOver } from '../../test/page'
import { nameBox, SAY_WHO } from '../who/test/askPage'
import { AgentsDialog } from './AgentsDialog'
import { RecheckDialog } from './RecheckDialog'

const nothing = () => undefined
const NOBODY = 'Nobody has said who they are, so no role can go on the record.'

/** A dialog that starts the agents, drawn over a desk that lists its people, with nobody at the page. */
async function asked(dialog: ReactElement, title: string) {
  const page = pageOver({ 'GET /api/meta': { json: aMeta() }, 'GET /api/controls': { json: aControls() } })
  render(dialog, { wrapper: page.wrapper })
  return within(await screen.findByRole('dialog', { name: title }))
}

describe('the dialogs that start the agents ask the name as every dialog of a tool does: they say whether the desk saved it', () => {
  it('Recheck says nobody has said who they are, and offers Say who you are inside it', async () => {
    const dialog = await asked(<RecheckDialog open onClose={nothing} start={nothing} />, 'Recheck')
    expect(await dialog.findByText(NOBODY)).toBeTruthy()
    expect(dialog.getByRole('button', { name: SAY_WHO })).toBeTruthy()
  })

  it('Run the agents says a name the desk did not save is not saved, as it is typed', async () => {
    const dialog = await asked(<AgentsDialog open onClose={nothing} start={nothing} />, 'Run the agents')
    fireEvent.change(nameBox(dialog), { target: { value: 'Dana Fox' } })
    expect(await dialog.findByText('Dana Fox is not saved at the desk, so no role can go on the record.')).toBeTruthy()
    expect(dialog.getByRole('button', { name: SAY_WHO })).toBeTruthy()
  })
})
