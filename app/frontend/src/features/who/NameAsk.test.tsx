import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ANA, aMeta } from '../../test/meta'
import { iAmThe, SAVES_WHO } from '../../test/people'
import { refusal } from '../../test/refusal'
import { posted } from '../../test/sent'
import { CHECKS, open, openDialog, typeName } from '../tools/test/toolsPage'
import { escape, nameBox, openDialogs, SAY_WHO } from './test/askPage'

const NOBODY = 'Nobody has said who they are, so no role can go on the record.'
const NOT_SAVED = 'Dana Fox is not saved at the desk, so no role can go on the record.'
const SERVER_SAYS = `${NOT_SAVED} Say who you are first: click your name in the top bar. Nothing was recorded.`

describe('a dialog that asks for a name says, before its button is pressed, whether the desk has saved that name', () => {
  it('starts from the person shown in the bar, when the desk has saved them, and says their name and their role', async () => {
    open(SAVES_WHO)
    await iAmThe(ANA)
    const dialog = await openDialog()
    expect(nameBox(dialog)).toHaveProperty('value', 'Ana Ruiz')
    expect(await dialog.findByText('Ana Ruiz is saved at the desk as AOMC analyst.')).toBeTruthy()
    expect(dialog.queryByRole('button', { name: SAY_WHO })).toBeNull()
  })

  it('says that nobody has said who they are, and offers Say who you are from inside the dialog', async () => {
    open()
    const dialog = await openDialog()
    expect(await dialog.findByText(NOBODY)).toBeTruthy()
    expect(dialog.getByRole('button', { name: SAY_WHO })).toBeTruthy()
  })

  it('judges the name as it is typed: a name the desk did not save is said so at once, and a saved one says its role', async () => {
    open()
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    expect(await dialog.findByText(NOT_SAVED)).toBeTruthy()
    expect(dialog.getByRole('button', { name: SAY_WHO })).toBeTruthy()
    typeName(dialog, ' tom  baker ')
    expect(await dialog.findByText('Tom Baker is saved at the desk as Execution trader.')).toBeTruthy()
    expect(dialog.queryByRole('button', { name: SAY_WHO })).toBeNull()
  })

  it('says it cannot tell when the desk could not read its people, and does not call the name unsaved', async () => {
    open({ 'GET /api/meta': { json: aMeta({ people: null }) } })
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    const sentence = "The desk's people could not be read, so this page cannot say whether the name is saved. The server decides."
    expect(await dialog.findByText(sentence)).toBeTruthy()
    expect(dialog.queryByText(NOT_SAVED)).toBeNull()
    expect(dialog.queryByRole('button', { name: SAY_WHO })).toBeNull()
  })

  it('still sends the name when the button is pressed, and shows the server\'s own refusal when the server refuses it: the server decides', async () => {
    const page = open({ 'POST /api/checks': refusal(403, SERVER_SAYS) })
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    expect(await dialog.findByText(NOT_SAVED)).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    expect(await screen.findByText(`Refused: ${SERVER_SAYS}`)).toBeTruthy()
    expect(posted(page).map((one) => one.body)).toEqual([{ by: 'Dana Fox' }])
  })
})

describe('a dialog that asks for a name offers the form where a person says who they are, in its own place, and comes back', () => {
  it('takes the place of the form inside the dialog, never opens a second dialog, and comes back with the name that was said', async () => {
    open(SAVES_WHO)
    const dialog = await openDialog()
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    expect(dialog.queryByRole('button', { name: CHECKS })).toBeNull()
    expect(openDialogs()).toHaveLength(1)
    fireEvent.change(nameBox(who), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(who.getByRole('button', { name: 'Save who I am' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: SAY_WHO })).toBeNull())
    const back = within(screen.getByRole('dialog', { name: CHECKS }))
    expect(nameBox(back)).toHaveProperty('value', 'Ana Ruiz')
    expect(await back.findByText('Ana Ruiz is saved at the desk as AOMC analyst.')).toBeTruthy()
    expect(openDialogs()).toHaveLength(1)
    expect(await screen.findByRole('button', { name: 'Ana Ruiz, AOMC analyst. Change who you are' })).toBeTruthy()
  })

  it('starts the form from the name that was typed, so that an unsaved name can be saved from the dialog', async () => {
    open(SAVES_WHO)
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    expect(nameBox(who)).toHaveProperty('value', 'Dana Fox')
  })

  it('comes back to the dialog when the form is cancelled, with the name said last and no other, and nothing sent', async () => {
    const page = open(SAVES_WHO)
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    fireEvent.click(who.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: SAY_WHO })).toBeNull())
    const back = within(screen.getByRole('dialog', { name: CHECKS }))
    expect(nameBox(back)).toHaveProperty('value', '')
    expect(await back.findByText(NOBODY)).toBeTruthy()
    expect(page.server.seen.filter((one) => one.method !== 'GET')).toEqual([])
  })

  it('moves the keyboard into the form, and back to the box of the name when the dialog comes back', async () => {
    open(SAVES_WHO)
    const dialog = await openDialog()
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    await waitFor(() => expect(document.activeElement).toBe(nameBox(who)))
    fireEvent.click(who.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(document.activeElement).toBe(nameBox(within(screen.getByRole('dialog', { name: CHECKS })))))
  })

  it('opens at its first step again when it was closed while the person was saying who they are', async () => {
    open()
    const dialog = await openDialog()
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    await screen.findByRole('region', { name: SAY_WHO })
    escape(CHECKS)
    await waitFor(() => expect(openDialogs()).toHaveLength(0))
    expect((await openDialog()).getByRole('button', { name: CHECKS })).toBeTruthy()
  })
})
