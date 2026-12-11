import { fireEvent, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { TOM } from '../../../test/meta'
import { posted, type Answers } from '../../../test/sent'
import { asPerson, newYorksResult } from '../test/holdPage'

const NOTE = 'Platform Support will call at 07:50.'
const POST = 'POST /api/notes'
const NOTE_KEPT = { id: 1, about: { kind: 'item', id: '5:ENG-003' }, text: NOTE, by: 'Tom Baker', role: 'execution_trader', at: '2026-12-01T21:40:00Z' }
const KEPT = { json: { ok: true, note: NOTE_KEPT } }

/** The result of the US alerts opened from its cell on the Board, with its note form open and a note typed, for Tom Baker. */
async function typedNote(answers?: Answers) {
  const page = await asPerson(TOM, { [POST]: KEPT, ...answers })
  const result = await newYorksResult()
  fireEvent.click(await result.findByRole('button', { name: 'Add a note' }))
  fireEvent.change(result.getByLabelText(/^Your note/), { target: { value: NOTE } })
  return { page, result }
}

describe('Today: a note on one item of a result, under a person\'s own name', () => {
  it('sends the day, the item it is about, the exact words and the name, and nothing before Add the note is pressed', async () => {
    const { page, result } = await typedNote()
    expect(posted(page)).toEqual([])
    fireEvent.click(result.getByRole('button', { name: 'Add the note' }))
    const sent = { day: 'practice', about: { kind: 'item', id: '5:ENG-003' }, text: NOTE, by: 'Tom Baker' }
    await waitFor(() => expect(posted(page).map((one) => [one.url, one.body])).toEqual([['/api/notes', sent]]))
  })

  it('says the note is on record, under the name, and where it is listed, and closes the form', async () => {
    const { result } = await typedNote()
    fireEvent.click(result.getByRole('button', { name: 'Add the note' }))
    expect((await result.findByRole('status')).textContent).toBe(`Your note: ${NOTE} · Tom Baker, Execution trader, 2026-12-01 21:40:00Z`)
    expect(result.queryByLabelText(/^Your note/)).toBeNull()
    expect(result.getByRole('button', { name: 'Add a note' })).toBeTruthy()
  })

  it('shows a refusal as the server words it, and keeps what was typed', async () => {
    const { result } = await typedNote({ [POST]: { status: 400, json: { error: { code: 'bad_note', message: 'A note is at most 500 characters.' } } } })
    fireEvent.click(result.getByRole('button', { name: 'Add the note' }))
    expect(await result.findByText('A note is at most 500 characters.')).toBeTruthy()
    expect(result.getByLabelText(/^Your note/)).toHaveProperty('value', NOTE)
  })

  it('asks for words before it sends anything, and stops the typing at the most the server keeps', async () => {
    const { page, result } = await typedNote()
    fireEvent.change(result.getByLabelText(/^Your note/), { target: { value: '   ' } })
    fireEvent.click(result.getByRole('button', { name: 'Add the note' }))
    expect((await result.findAllByText('Write the note first.')).length).toBeGreaterThan(0)
    expect(posted(page)).toEqual([])
    expect(result.getByLabelText('Your note (1 to 500 characters)').getAttribute('maxlength')).toBe('500')
  })

  it('keeps the name the form starts with, which is the name said last', async () => {
    const { result } = await typedNote()
    expect(result.getByLabelText('Your name')).toHaveProperty('value', 'Tom Baker')
  })

  it('goes back to the button, and sends nothing, when the person cancels', async () => {
    const { page, result } = await typedNote()
    fireEvent.click(result.getByRole('button', { name: 'Cancel' }))
    expect(result.getByRole('button', { name: 'Add a note' })).toBeTruthy()
    expect(posted(page)).toEqual([])
  })
})
