import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { CHANGED_WHILE_OPEN } from '../../lib/decisionWords'
import { aMorning, withNewText } from '../../test/morning'
import { dialogNamed } from '../../test/parts'
import { posted, type Answers } from '../../test/sent'
import { LATE_MS, tick } from '../../test/time'
import { APPROVE_PLATFORM, approving, asAna, platformCard, POST, TAKEN } from './test/decidePage'

describe('To decide: a decision on a draft is two steps, under a name, on the text that was read', () => {
  it('sends nothing at the first press, and at the confirm sends the day, the draft, the answer, the name and the fingerprint, and then closes', async () => {
    const { page, dialog } = await approving()
    expect(posted(page)).toEqual([])
    expect(dialog.getByText('a1b2c3d4e5f6')).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([APPROVE_PLATFORM]))
    expect(posted(page).map((one) => one.headers.get('X-App-Token'))).toEqual(['a-token-for-the-tests'])
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('asks a reason for a rejection, sends nothing without it, and sends it with the fingerprint when it is given', async () => {
    const page = await asAna()
    fireEvent.click((await platformCard()).getByRole('button', { name: 'Reject with a reason' }))
    const dialog = await dialogNamed('Reject the draft to Platform Support')
    fireEvent.click(dialog.getByRole('button', { name: 'Reject this text' }))
    expect((await dialog.findAllByText('Say why you are rejecting it.')).length).toBeGreaterThan(0)
    expect(posted(page)).toEqual([])
    fireEvent.change(dialog.getByLabelText('Why are you rejecting it?'), { target: { value: 'The subject is not clear.' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Reject this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([{ ...APPROVE_PLATFORM, decision: 'rejected', note: 'The subject is not clear.' }]))
  })

  it('takes the name from the form, which starts as the name said last, so a decision carries the name that was typed and no other', async () => {
    const { page, dialog } = await approving()
    expect(dialog.getByLabelText('Your name')).toHaveProperty('value', 'Ana Ruiz')
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz, for Ben' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([{ ...APPROVE_PLATFORM, by: 'Ana Ruiz, for Ben' }]))
  })

  it('asks for a name when the box is empty, and sends nothing', async () => {
    const { page, dialog } = await approving()
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: '' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    expect((await dialog.findAllByText('Type your name. A decision always needs a person.')).length).toBeGreaterThan(0)
    expect(posted(page)).toEqual([])
  })
})

describe('To decide: the text a person decides on is the text they were shown', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  /** The server's day moves: the version is another, and the draft to Platform Support has a line more, so a fingerprint of its own. */
  const moving = () => {
    const state = { moved: false }
    const answers: Answers = {
      'GET /api/version': () => ({ json: { version: state.moved ? 'v2' : 'v1' } }),
      'GET /api/morning': () => ({ json: state.moved ? withNewText('Platform Support.md') : aMorning() }),
    }
    return { state, answers }
  }

  it('turns the confirm off, and says why, when the text changes while the dialog is open, and sends nothing', async () => {
    const { state, answers } = moving()
    const { page, dialog } = await approving(answers)
    state.moved = true
    await tick(WATCH_MS)
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    const confirm = dialog.getByRole('button', { name: 'Approve this text' })
    expect(confirm.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(confirm)
    await tick(WATCH_MS)
    expect(posted(page)).toEqual([])
  })

  it('turns the confirm off when the server answers 409 draft_changed, and the page reads the draft again', async () => {
    const changed = { status: 409, json: { error: { code: 'draft_changed', message: 'The draft changed after you read it.' } } }
    const { page, dialog } = await approving({ [POST]: changed })
    const readBefore = page.server.asked().filter((asked) => asked.startsWith('GET /api/morning')).length
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    expect(dialog.getByText('The draft changed after you read it.')).toBeTruthy()
    expect(dialog.getByRole('button', { name: 'Approve this text' }).getAttribute('aria-disabled')).toBe('true')
    await waitFor(() => expect(page.server.asked().filter((asked) => asked.startsWith('GET /api/morning')).length).toBeGreaterThan(readBefore))
  })

  it('starts a new decision on the new text after the dialog is closed and the draft is read again', async () => {
    const { state, answers } = moving()
    const { page, dialog } = await approving(answers)
    state.moved = true
    await tick(WATCH_MS)
    await dialog.findByText(CHANGED_WHILE_OPEN)
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    fireEvent.click((await platformCard()).getByRole('button', { name: 'Approve' }))
    const again = await dialogNamed('Approve the draft to Platform Support')
    fireEvent.click(again.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([{ ...APPROVE_PLATFORM, sha256: 'f'.repeat(64) }]))
  })
})

describe('To decide: a decision whose answer comes late', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('sends once when the confirm is pressed twice while the server is answering', async () => {
    const { page, dialog } = await approving({ [POST]: { ...TAKEN, delayMs: LATE_MS } })
    const confirm = dialog.getByRole('button', { name: 'Approve this text' })
    fireEvent.click(confirm)
    fireEvent.click(confirm)
    await waitFor(() => expect(posted(page)).toHaveLength(1))
    expect(screen.getByRole('dialog')).toBeTruthy()
    await tick(LATE_MS)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(posted(page)).toHaveLength(1)
  })
})
