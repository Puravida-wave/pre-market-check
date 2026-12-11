import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { DecideDraft } from '../../api/morning'
import { aMeta, ANA, BEN } from '../../test/meta'
import { aMorning, aMorningWithNoRun, DRAFTS } from '../../test/morning'
import { screenWords } from '../../test/parts'
import { iAmThe } from '../../test/people'
import { answer, main } from '../../test/screen'
import { approvals, draftCard, SAID } from './test/approvalsPage'

describe('To decide: what waits for a person, in full, with nothing sent', () => {
  it('says that nothing is sent, and who may decide, before a person has said who they are', async () => {
    approvals()
    await draftCard('Broker')
    expect(screenWords()).toContain('Nothing is sent. A decision here is recorded under your name, on the exact text you read.')
    expect(screenWords()).toContain('Only the AOMC analyst approves or rejects drafts. Say who you are first.')
  })

  it('has Change who you are beside that line, which opens the form where a person says who they are and sends nothing', async () => {
    const page = approvals()
    await draftCard('Broker')
    fireEvent.click(within(screen.getByRole('main')).getByRole('button', { name: 'Change who you are' }))
    expect(await screen.findByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
    expect(page.server.seen.filter((one) => one.method !== 'GET')).toEqual([])
  })

  it('shows where each draft stands in words, and the gate\'s own sentence when approval is closed', async () => {
    approvals()
    const broker = await draftCard('Broker')
    expect(broker.getByText('Waiting for a person')).toBeTruthy()
    expect(broker.getByText('Approval is closed:')).toBeTruthy()
    expect(broker.getByText('The number check has not passed on the findings as they are now.')).toBeTruthy()
    expect((await draftCard('Platform Support')).queryByText('Approval is closed:')).toBeNull()
  })

  it('shows the exact text in full on the card, with its file and its fingerprint, and the grader\'s marks as advice', async () => {
    approvals()
    const card = await draftCard('Broker')
    expect(card.getByLabelText('The exact text of the draft to Broker').textContent).toContain('UBS borrow response delayed')
    expect(card.getByText('Broker.md')).toBeTruthy()
    expect(card.getByTitle('0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0')).toBeTruthy()
    expect(card.getByText('Advice from the AI grader')).toBeTruthy()
  })

  it('says what a draft that changed after it was decided no longer covers, and asks for a new decision', async () => {
    const decision: NonNullable<DecideDraft['decision']> = {
      decision: 'approved', by: 'Ana Ruiz', role: 'aomc_analyst', at: '2026-12-01T21:40:11Z', story_at: '07:54', note: '', standing: 'changed',
    }
    const changed = DRAFTS.map((draft) => (draft.name === 'Platform Support.md' ? { ...draft, state: 'changed' as const, decision } : draft))
    approvals({ 'GET /api/morning': { json: aMorning({ decide: { drafts: changed, explanations: [] } }) } })
    const card = await draftCard('Platform Support')
    expect(card.getByText('Text changed since it was decided')).toBeTruthy()
    expect(card.getByText('This decision no longer covers the text.')).toBeTruthy()
    expect(card.getByText(/The draft changed after Ana Ruiz decided\. Read the text and decide again\./)).toBeTruthy()
  })

  it('leaves a draft that was decided to the audit trail, and links to it', async () => {
    approvals()
    await draftCard('Broker')
    expect(main().queryByRole('article', { name: 'Draft to ATI' })).toBeNull()
    expect(main().getByRole('link', { name: 'What was already decided is under Record' }).getAttribute('href')).toBe('#/record')
  })

  it('says the text of what waits could not be read, in the server\'s sentence, and names what still waits', async () => {
    approvals({
      'GET /api/morning': {
        json: aMorning({ decide: null, problems: [{ part: 'decide', sentence: 'The drafts folder could not be read.' }] }),
      },
    })
    expect(await screen.findByText('What a decision needs could not be read.')).toBeTruthy()
    expect(screenWords()).toContain('The drafts folder could not be read. Still waiting, by the server\'s list: Platform Support.md, Broker.md, 10:ENG-001.')
    expect(main().queryByRole('article')).toBeNull()
    expect(answer()).toBe('Waiting for you: 2 drafts to decide, 1 explanation to confirm, and the text of 3 items could not be read.')
  })
})

describe('To decide: who may decide, and a day with nothing to decide', () => {
  it('turns approve off while the gate is closed, and reject stays on, because rejecting is never blocked', async () => {
    approvals()
    await iAmThe(ANA)
    const card = await draftCard('Broker')
    expect(card.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(card.getByRole('button', { name: 'Reject with a reason' }).getAttribute('aria-disabled')).not.toBe('true')
    fireEvent.click(card.getByRole('button', { name: 'Approve' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('turns both off for a role that may not decide drafts, and says which role may and what this person is saved as', async () => {
    approvals()
    await iAmThe(BEN)
    const card = await draftCard('Platform Support')
    expect(card.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(card.getByRole('button', { name: 'Reject with a reason' }).getAttribute('aria-disabled')).toBe('true')
    expect(screenWords()).toContain('Only the AOMC analyst may approve or reject a draft. Ben Okoye is saved as Engineer.')
  })

  it('keeps approve off for a page where nobody has said who they are', async () => {
    const page = approvals()
    const card = await draftCard('Platform Support')
    expect(card.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(page.server.seen.filter((one) => one.method === 'POST')).toEqual([])
  })

  it('says nothing waits, in one sentence, when the lists of what waits are empty', async () => {
    const day = aMorning().morning
    approvals({ 'GET /api/morning': { json: aMorning({ morning: { ...day, waiting: { drafts: [], explanations: [] } } }) } })
    await screen.findByText('Nothing waits for you.')
    expect(answer()).toBe('Nothing waits for you.')
    expect(main().queryByText('Drafts to decide')).toBeNull()
  })

  it('says how fresh the data is, in the one line every desk screen has, under the sentence', async () => {
    approvals()
    await draftCard('Broker')
    const line = main().getByText((_content, element) => element?.classList.contains('dx-freshness') === true)
    expect(line.textContent).toBe('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: not recorded')
  })

  it('says why nothing waits, in the server\'s own words for the agents, in a part of its own, and not as a bare nothing', async () => {
    const day = aMorning().morning
    approvals({ 'GET /api/morning': { json: aMorning({ morning: { ...day, waiting: { drafts: [], explanations: [] } } }) } })
    const why = within(await screen.findByRole('region', { name: 'Nothing to decide' }))
    expect(why.getByText(aMorning().agent.reason)).toBeTruthy()
  })

  it('says there is no run for the day, and offers to run the checks as the one main button', async () => {
    approvals({ 'GET /api/morning': { json: aMorningWithNoRun() } })
    expect(await screen.findByText('Nothing waits for you: there is no run for this day.')).toBeTruthy()
    expect(main().getByRole('button', { name: 'Run the checks' })).toBeTruthy()
    expect(main().queryByText('Drafts to decide')).toBeNull()
  })

  it('runs the checks on the repo in real mode, and asks no time to judge the day at', async () => {
    approvals({ 'GET /api/meta': { json: aMeta({ mode: 'real', sandbox: null }) }, 'GET /api/morning': { json: aMorningWithNoRun() } })
    fireEvent.click(await screen.findByRole('button', { name: 'Run the checks' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect(dialog.getByText(/They run on the repo, as \.\/pm run does\./)).toBeTruthy()
    expect(dialog.queryByLabelText('Judge the day at (optional)')).toBeNull()
  })
})

describe('To decide: a reading that failed, and a server that is gone', () => {
  it('says which reading failed, with the server\'s sentence, and reads again on request', async () => {
    let failing = true
    const refusal = { status: 409, json: { error: { code: 'unreadable', message: 'The morning could not be read.' } } }
    approvals({ 'GET /api/morning': () => (failing ? refusal : { json: aMorning() }) })
    expect(await screen.findByText('The morning could not be read.')).toBeTruthy()
    expect(main().getByRole('heading', { level: 1, name: 'To decide' })).toBeTruthy()
    failing = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(SAID)).toBeTruthy()
  })
})
