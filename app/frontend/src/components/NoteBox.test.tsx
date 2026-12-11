import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { openMarket } from '../features/board/test/boardPage'
import { asPerson } from '../features/board/test/holdPage'
import { asAna, platformCard } from '../features/approvals/test/decidePage'
import { TOM } from '../test/meta'
import { posted } from '../test/sent'

const POST = 'POST /api/notes'
const kept = (about: { kind: string; id: string }, text: string) => ({
  json: { ok: true, note: { id: 1, about, text, by: 'Ana Ruiz', role: 'aomc_analyst', at: '2026-12-01T21:40:00Z' } },
})

/** Type a note into the box that Add a note opened, in this part of the page, and add it. */
function writeNote(part: ReturnType<typeof within>, text: string) {
  fireEvent.click(part.getByRole('button', { name: 'Add a note' }))
  fireEvent.change(part.getByLabelText(/^Your note/), { target: { value: text } })
  fireEvent.click(part.getByRole('button', { name: 'Add the note' }))
}

describe('a note box on a market, a draft and an explanation', () => {
  it('writes a note about a market from its panel, sends it about that market, and keeps it under the box with its name and time', async () => {
    const about = { kind: 'market', id: 'XLON' }
    const page = await asPerson(TOM, { [POST]: kept(about, 'London waits for Platform Support.') })
    const panel = await openMarket('London')
    writeNote(panel, 'London waits for Platform Support.')
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([
      { day: 'practice', about, text: 'London waits for Platform Support.', by: 'Tom Baker' },
    ]))
    const said = await panel.findByRole('status')
    expect(said.textContent).toBe('Your note: London waits for Platform Support. · Ana Ruiz, AOMC analyst, 2026-12-01 21:40:00Z')
  })

  it('writes a note about a draft, by the name To decide shows, and shows the server\'s refusal word for word, keeping what was typed', async () => {
    const refusal = { status: 404, json: { error: { code: 'not_in_this_run', message: 'No draft called Platform Support.md is in this run.' } } }
    const page = await asAna({ [POST]: refusal })
    const card = await platformCard()
    writeNote(card, 'Check the subject line.')
    expect(await card.findByText('No draft called Platform Support.md is in this run.')).toBeTruthy()
    expect(card.getByLabelText(/^Your note/)).toHaveProperty('value', 'Check the subject line.')
    expect(posted(page).map((one) => one.body)).toEqual([
      { day: 'practice', about: { kind: 'draft', id: 'Platform Support.md' }, text: 'Check the subject line.', by: 'Ana Ruiz' },
    ])
  })

  it('writes a note about an explanation, by its item, from To decide', async () => {
    const about = { kind: 'item', id: '10:ENG-001' }
    const page = await asAna({ [POST]: kept(about, 'The agents may be right.') })
    const card = within(await screen.findByRole('article', { name: 'Explanation for 10:ENG-001' }))
    writeNote(card, 'The agents may be right.')
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([
      { day: 'practice', about, text: 'The agents may be right.', by: 'Ana Ruiz' },
    ]))
  })
})
