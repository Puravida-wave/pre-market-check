import { fireEvent, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { CHANGED_WHILE_OPEN } from '../../lib/decisionWords'
import { aMorning, withNewText } from '../../test/morning'
import { dialogNamed } from '../../test/parts'
import { posted, type Answers } from '../../test/sent'
import { tick } from '../../test/time'
import { asAna, platformCard } from './test/decidePage'

const BOX = 'Your version of the draft to Platform Support'
const MOVED = 'The agent changed this draft while you edited it. Cancel, read the new text, and edit again.'

describe('To decide: an edit begun on a draft the agent then changes', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('is never approved against the new text: the card says the draft changed, and the confirm is off and sends nothing', async () => {
    const state = { moved: false }
    const answers: Answers = {
      'GET /api/version': () => ({ json: { version: state.moved ? 'v2' : 'v1' } }),
      'GET /api/morning': () => ({ json: state.moved ? withNewText('Platform Support.md') : aMorning() }),
    }
    const page = await asAna(answers)
    const card = await platformCard()
    fireEvent.click(card.getByRole('button', { name: 'Edit' }))
    state.moved = true
    await tick(WATCH_MS)
    expect(await card.findByText(MOVED)).toBeTruthy()
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    const dialog = await dialogNamed('Approve the draft to Platform Support')
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await tick(WATCH_MS)
    expect(posted(page)).toEqual([])
  })

  it('starts afresh on the new text after Cancel', async () => {
    const state = { moved: false }
    const answers: Answers = {
      'GET /api/version': () => ({ json: { version: state.moved ? 'v2' : 'v1' } }),
      'GET /api/morning': () => ({ json: state.moved ? withNewText('Platform Support.md') : aMorning() }),
    }
    await asAna(answers)
    const card = await platformCard()
    fireEvent.click(card.getByRole('button', { name: 'Edit' }))
    state.moved = true
    await tick(WATCH_MS)
    await card.findByText(MOVED)
    fireEvent.click(card.getByRole('button', { name: 'Cancel' }))
    fireEvent.click(card.getByRole('button', { name: 'Edit' }))
    await waitFor(() => expect(card.queryByText(MOVED)).toBeNull())
    expect(card.getByLabelText(BOX)).toHaveProperty('value', withNewText('Platform Support.md').decide?.drafts[0]?.text)
  })
})
