import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aMorning } from '../../test/morning'
import { aFeedback } from './test/answers'
import { decisions } from './test/decisionsPage'

const NOTHING_ON_FILE = aFeedback({ drafts: [], explanations: [], hold_or_trade: [], notes: [] })

describe('Record: how fresh it is, and why nothing is on file', () => {
  it('says how fresh the data is, in the one line every desk screen has, under the sentence', async () => {
    decisions()
    await screen.findByText('On file for this day: 2 decisions on drafts, 1 confirmation, 1 hold or trade and 3 notes.')
    const line = screen.getByRole('main').querySelector('.dx-freshness')
    expect(line?.textContent).toBe('Data as of: 07:45 · Checks done: 2026-12-01 21:36:52Z · Started by: not recorded')
  })

  it('says why nothing is on file, in the server\'s own words for the agents, in a part of its own, and not as a bare nothing', async () => {
    decisions(NOTHING_ON_FILE)
    const why = within(await screen.findByRole('region', { name: 'Nothing on file' }))
    expect(why.getByText(aMorning().agent.reason)).toBeTruthy()
  })

  it('says the agents\' status could not be read, in the server\'s sentence, when the morning that holds it could not be', async () => {
    const refusal = { status: 409, json: { error: { code: 'unreadable', message: 'runs/practice/run.json is not valid JSON.' } } }
    decisions(NOTHING_ON_FILE, { answers: { 'GET /api/morning': refusal } })
    const why = within(await screen.findByRole('region', { name: 'Nothing on file' }))
    expect(await why.findByText(/The agents' status could not be read: runs\/practice\/run\.json is not valid JSON\./)).toBeTruthy()
  })

  it('says it only when nothing at all is on file: one record, of any kind, and there is no such part', async () => {
    decisions(aFeedback({ drafts: [], explanations: [], hold_or_trade: [], notes: aFeedback().notes }))
    await screen.findByRole('region', { name: 'Feedback' })
    expect(screen.queryByRole('region', { name: 'Nothing on file' })).toBeNull()
  })

  it('does not say a list that could not be read is empty, so it says nothing of why nothing is on file', async () => {
    const problems = [{ part: 'notes', sentence: 'feedback/notes/practice.json could not be opened.' }]
    decisions(aFeedback({ drafts: [], explanations: [], hold_or_trade: [], notes: null, problems }))
    await screen.findByText('feedback/notes/practice.json could not be opened.')
    expect(screen.queryByRole('region', { name: 'Nothing on file' })).toBeNull()
  })
})
