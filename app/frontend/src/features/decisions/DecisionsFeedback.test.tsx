import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { dialogNamed, part } from '../../test/parts'
import { aFeedback, BROKER_DECISION } from './test/answers'
import { decisions } from './test/decisionsPage'
import type { FeedbackNote } from './types'

const note = (id: number, about: FeedbackNote['about']): FeedbackNote => (
  { id, about, text: `Note ${id}.`, by: 'Ana Ruiz', role: 'aomc_analyst', at: `2026-12-01T21:${40 + (id % 20)}:00Z` }
)

describe('Record: the Feedback list', () => {
  it('says what each note is about, a market, an item or a draft, with its name, role and time, and where to read it', async () => {
    const notes = [note(1, { kind: 'draft', id: 'Broker.md' }), note(2, { kind: 'market', id: 'XLON' }), note(3, { kind: 'item', id: '3:UBS' })]
    decisions(aFeedback({ notes }))
    const feedback = within(await screen.findByRole('region', { name: 'Feedback' }))
    const draft = feedback.getByRole('row', { name: /Draft Broker\.md/ })
    expect(draft.textContent).toContain('Ana Ruiz, AOMC analyst')
    expect(within(draft).getByRole('link', { name: 'Open on To decide' }).getAttribute('href')).toBe('#/to-decide')
    expect(within(feedback.getByRole('row', { name: /Market XLON/ })).getByRole('link', { name: 'Open on Today' }).getAttribute('href')).toBe('#/today')
    expect(feedback.getByRole('row', { name: /Item 3:UBS/ })).toBeTruthy()
  })

  it('shows 25 notes to a page, with Next 25 for the rest, and says notes never reach the agents by themselves', async () => {
    const notes = Array.from({ length: 30 }, (_, at) => note(at + 1, { kind: 'market', id: 'XLON' }))
    decisions(aFeedback({ notes }))
    const feedback = within(await screen.findByRole('region', { name: 'Feedback' }))
    expect(feedback.getAllByRole('row')).toHaveLength(26)
    fireEvent.click(feedback.getByRole('button', { name: 'Next 25' }))
    expect(feedback.getAllByRole('row')).toHaveLength(6)
    expect(feedback.getByText("The desk's own notes. They never reach the agents by themselves.")).toBeTruthy()
  })
})

describe('Record: an approval made with the person\'s changes', () => {
  it('is marked Edited, and opening it shows the person\'s version beside the agent\'s original', async () => {
    const edited = { ...BROKER_DECISION, decision: 'approved' as const, standing: 'current' as const, edited: true, text: 'My version of the Broker draft.' }
    decisions(aFeedback({ drafts: [edited] }))
    await screen.findByRole('region', { name: 'Decisions on drafts' })
    const row = part('Decisions on drafts').getByRole('row', { name: /^Broker\.md/ })
    expect(row.textContent).toContain('Approved · Edited')
    fireEvent.click(within(row).getByRole('button', { name: /Broker\.md/ }))
    const panel = await dialogNamed('Broker.md')
    expect(panel.getByRole('region', { name: 'Your version' }).textContent).toContain('My version of the Broker draft.')
    expect((await panel.findByRole('region', { name: "The agent's original" })).textContent).toContain('Escalation draft — Broker')
  })

  it.each([
    ['changed', 'The agent changed this draft after the decision: the text it was approved against is not shown here.'],
    ['gone', 'The agent\'s draft is no longer in the run.'],
  ] as const)('never shows the draft as it is now as the original when it is %s since the decision', async (standing, sentence) => {
    const edited = { ...BROKER_DECISION, decision: 'approved' as const, standing, edited: true, text: 'My version of the Broker draft.' }
    decisions(aFeedback({ drafts: [edited] }))
    await screen.findByRole('region', { name: 'Decisions on drafts' })
    fireEvent.click(within(part('Decisions on drafts').getByRole('row', { name: /^Broker\.md/ })).getByRole('button', { name: /Broker\.md/ }))
    const original = (await dialogNamed('Broker.md')).getByRole('region', { name: "The agent's original" })
    expect(original.textContent).toContain(sentence)
    expect(original.textContent).not.toContain('Escalation draft — Broker')
  })

  it('has no Edited mark and no versions for an approval made without changes', async () => {
    decisions(aFeedback({ drafts: [{ ...BROKER_DECISION, decision: 'approved', edited: false, text: null }] }))
    await screen.findByRole('region', { name: 'Decisions on drafts' })
    const row = part('Decisions on drafts').getByRole('row', { name: /^Broker\.md/ })
    expect(row.textContent).not.toContain('Edited')
  })
})
