import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { DecideExplanation } from '../../api/morning'
import { WATCH_MS } from '../../api/polling'
import { CHANGED_WHILE_OPEN } from '../../lib/decisionWords'
import { ANA, TOM } from '../../test/meta'
import { aMorning, withNewExplanation } from '../../test/morning'
import { openApp } from '../../test/open'
import { dialogNamed } from '../../test/parts'
import { iAmThe, SAVES_WHO } from '../../test/people'
import { main } from '../../test/screen'
import { tick } from '../../test/time'

const CONFIRM_ENG = { day: 'practice', item_id: '10:ENG-001', decision: 'confirmed', by: 'Ana Ruiz', digest: 'digest-eng-001' }
const POST = 'POST /api/explanations/decision'
const TAKEN = { json: { ok: true, record: { item_id: '10:ENG-001', decision: 'confirmed' } } }

type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']

const posted = (page: ReturnType<typeof openApp>) => page.server.seen.filter((one) => one.method === 'POST')
const card = async () => within(await screen.findByRole('article', { name: 'Explanation for 10:ENG-001' }))

/** Ana presses Approve on the explanation of the one item the agents explained: the second step is open. */
async function confirming(answers: Answers = {}) {
  const page = openApp({ hash: '/to-decide', answers: { ...SAVES_WHO, [POST]: TAKEN, ...answers } })
  await iAmThe(ANA)
  fireEvent.click((await card()).getByRole('button', { name: 'Approve' }))
  return { page, dialog: await dialogNamed('Approve the explanation for 10:ENG-001') }
}

describe('To decide: an explanation the agents gave is approved or rejected by a person, under a name, and goes on record as confirmed or refused', () => {
  it('labels what code said and what the agents said, apart, and shows the state by its words', async () => {
    openApp({ hash: '/to-decide' })
    const explanation = await card()
    expect(explanation.getByText('Code said')).toBeTruthy()
    expect(explanation.getByText('The agents\' explanation')).toBeTruthy()
    expect(explanation.getByText('discrepancy')).toBeTruthy()
    expect(explanation.getByText(/The EU backup engine is not live\./)).toBeTruthy()
  })

  it('sends nothing at the first press, and at the confirm sends the item, the answer, the name and the digest it was shown', async () => {
    const { page, dialog } = await confirming()
    expect(posted(page)).toEqual([])
    expect(dialog.getByText(/The agents say: The EU backup engine is not live\./)).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Approve the explanation' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([CONFIRM_ENG]))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('asks why for a rejection, sends nothing without it, and records it as refused', async () => {
    const page = openApp({ hash: '/to-decide', answers: { ...SAVES_WHO, [POST]: TAKEN } })
    await iAmThe(ANA)
    fireEvent.click((await card()).getByRole('button', { name: 'Reject with a reason' }))
    const dialog = await dialogNamed('Reject the explanation for 10:ENG-001')
    fireEvent.click(dialog.getByRole('button', { name: 'Reject the explanation' }))
    expect((await dialog.findAllByText('Say why you are rejecting it.')).length).toBeGreaterThan(0)
    expect(posted(page)).toEqual([])
    fireEvent.change(dialog.getByLabelText('Why are you rejecting it?'), { target: { value: 'The release note says another week.' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Reject the explanation' }))
    const refused = { ...CONFIRM_ENG, decision: 'refused', note: 'The release note says another week.' }
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([refused]))
  })

  it('lets any saved person approve or reject an explanation, whatever their role: the contract asks only that the name is saved', async () => {
    openApp({ hash: '/to-decide', answers: SAVES_WHO })
    await iAmThe(TOM)
    const explanation = await card()
    expect(explanation.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBeNull()
    expect(explanation.getByRole('button', { name: 'Reject with a reason' }).getAttribute('aria-disabled')).toBeNull()
  })

  it('keeps approve and reject off until a saved person is at the page, and says to say who you are first', async () => {
    openApp({ hash: '/to-decide' })
    const explanation = await card()
    expect(explanation.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(explanation.getByRole('button', { name: 'Reject with a reason' }).title)
      .toBe('Say who you are first: only a saved person may approve or reject an explanation.')
  })

  it('says who confirmed an explanation, in what role and when, and that it changed after, when it did', async () => {
    const decided: NonNullable<DecideExplanation['confirmation']> = {
      decision: 'confirmed', by: 'Ana Ruiz', role: 'aomc_analyst', at: '2026-12-01T21:41:00Z', story_at: '07:55', note: 'Release note read.', current: false,
    }
    const day = aMorning()
    const explanations = (day.decide?.explanations ?? []).map((one) => ({ ...one, confirmation: decided }))
    openApp({ hash: '/to-decide', answers: { 'GET /api/morning': { json: aMorning({ decide: { drafts: day.decide?.drafts ?? [], explanations } }) } } })
    const text = (await card()).getByText(/^Confirmed by/).textContent
    expect(text).toContain('Confirmed by Ana Ruiz, AOMC analyst, 2026-12-01 21:41:00Z')
    expect(text).toContain('Note: Release note read.')
    expect(text).toContain('The explanation changed after this, so it needs a person again.')
  })
})

describe('To decide: the explanation a person approves is the explanation they were shown', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('turns the confirm off, and says why, when the agents\' words change while the dialog is open, and sends nothing', async () => {
    const state = { moved: false }
    const { page, dialog } = await confirming({
      'GET /api/version': () => ({ json: { version: state.moved ? 'v2' : 'v1' } }),
      'GET /api/morning': () => ({ json: state.moved ? withNewExplanation('10:ENG-001') : aMorning() }),
    })
    state.moved = true
    await tick(WATCH_MS)
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    const confirm = dialog.getByRole('button', { name: 'Approve the explanation' })
    expect(confirm.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(confirm)
    expect(posted(page)).toEqual([])
  })

  it('turns the confirm off when the server answers 409 explanation_changed', async () => {
    const changed = { status: 409, json: { error: { code: 'explanation_changed', message: 'The explanation changed after you read it.' } } }
    const { dialog } = await confirming({ [POST]: changed })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve the explanation' }))
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    expect(dialog.getByText('The explanation changed after you read it.')).toBeTruthy()
    expect(main().getByRole('article', { name: 'Explanation for 10:ENG-001' })).toBeTruthy()
  })
})
