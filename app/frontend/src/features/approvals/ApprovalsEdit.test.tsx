import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aMorning, DRAFTS, EXPLANATIONS } from '../../test/morning'
import { dialogNamed } from '../../test/parts'
import { posted } from '../../test/sent'
import { APPROVE_PLATFORM, asAna, platformCard, POST } from './test/decidePage'

const ORIGINAL = DRAFTS[0]?.text ?? ''
const MINE = `${ORIGINAL}\nPlease call before 07:50.`
const EDITED_TAKEN = { json: { ok: true, record: { draft: 'Platform Support.md', decision: 'approved', edited: true, text: MINE } } }
const BOX = 'Your version of the draft to Platform Support'

/** Ana has pressed Edit on the draft to Platform Support, and typed her version. */
async function editing(answers?: Parameters<typeof asAna>[0]) {
  const page = await asAna(answers)
  const card = await platformCard()
  fireEvent.click(card.getByRole('button', { name: 'Edit' }))
  return { page, card }
}

describe('To decide: edit a draft, then approve it', () => {
  it('turns the text into a box prefilled with the text as it was read, and Cancel puts the text back and sends nothing', async () => {
    const { page, card } = await editing()
    expect(card.getByLabelText(BOX)).toHaveProperty('value', ORIGINAL)
    fireEvent.change(card.getByLabelText(BOX), { target: { value: MINE } })
    fireEvent.click(card.getByRole('button', { name: 'Cancel' }))
    expect(card.queryByLabelText(BOX)).toBeNull()
    expect(card.getByRole('button', { name: 'Edit' })).toBeTruthy()
    expect(posted(page)).toEqual([])
  })

  it('sends the person\'s version with the original\'s fingerprint when they approve a text they changed, and says it was kept', async () => {
    const { page, card } = await editing({ [POST]: EDITED_TAKEN })
    fireEvent.change(card.getByLabelText(BOX), { target: { value: MINE } })
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    const dialog = await dialogNamed('Approve the draft to Platform Support')
    expect(dialog.getByText(/You changed the text\. Your version is kept as yours/)).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([{ ...APPROVE_PLATFORM, text: MINE }]))
    const said = await screen.findByText(/^Approved with your changes: the draft to Platform Support\./)
    expect(said.getAttribute('role')).toBe('status')
  })

  it('sends no text when the box still holds the text that was read, as an approval did before', async () => {
    const { page, card } = await editing()
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([APPROVE_PLATFORM]))
  })

  it('sends no text when only the line endings differ, as a browser box turns a CRLF draft into LF lines', async () => {
    const crlf = DRAFTS.map((draft, at) => (at === 0 ? { ...draft, text: ORIGINAL.replaceAll('\n', '\r\n') } : draft))
    const { page, card } = await editing({ 'GET /api/morning': { json: aMorning({ decide: { drafts: crlf, explanations: EXPLANATIONS } }) } })
    fireEvent.change(card.getByLabelText(BOX), { target: { value: MINE } })          // a line typed, and taken out again
    fireEvent.change(card.getByLabelText(BOX), { target: { value: ORIGINAL } })
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([APPROVE_PLATFORM]))
  })

  it('never sends text with a rejection, whatever is in the box', async () => {
    const { page, card } = await editing()
    fireEvent.change(card.getByLabelText(BOX), { target: { value: MINE } })
    fireEvent.click(card.getByRole('button', { name: 'Reject with a reason' }))
    const dialog = await dialogNamed('Reject the draft to Platform Support')
    fireEvent.change(dialog.getByLabelText('Why are you rejecting it?'), { target: { value: 'Not clear.' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Reject this text' }))
    const rejection = { ...APPROVE_PLATFORM, decision: 'rejected', note: 'Not clear.' }
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([rejection]))
  })

  it('shows the server\'s sentence word for word when it refuses the approval, and keeps what was typed', async () => {
    const message = 'The gate is closed: the number check has not passed on the findings as they are now.'
    const { card } = await editing({ [POST]: { status: 409, json: { error: { code: 'approval_blocked', message } } } })
    fireEvent.change(card.getByLabelText(BOX), { target: { value: MINE } })
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    const dialog = await dialogNamed('Approve the draft to Platform Support')
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    expect(await dialog.findByText(message)).toBeTruthy()
    expect(card.getByLabelText(BOX)).toHaveProperty('value', MINE)
  })
})
