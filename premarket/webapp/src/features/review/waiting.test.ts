import { describe, expect, it } from 'vitest'
import { practiceRun } from '../../test/practiceFixtures'
import { decisionOf } from '../../test/runState'
import { decisionsKey } from './waiting'

const draft = (patch = {}) => ({ name: 'Broker.md', owner: 'Broker', text: 't', sha256: 's', blocked: [], out_of_date_note: null, out_of_date_detail: [], decision: null, marks: null, ...patch })
const decided = (at: string, standing: 'current' | 'changed' = 'current') => decisionOf({ at, standing })
const explained = (confirmation: null | { current: boolean; at: string }) => ({
  item_id: '3:UBS', engine_state: 'missing_evidence', finding_id: null, explanation: 'x', citations: [], digest: 'd',
  confirmation: confirmation && { decision: 'confirmed' as const, by: 'Ana Ruiz', role: 'aomc_analyst', story_at: '07:54', note: '', ...confirmation },
})

describe('the key of what waits for a person', () => {
  it('is empty with no run, and the same while nothing is decided', () => {
    expect(decisionsKey(null)).toBe('')
    expect(decisionsKey(practiceRun({ drafts: [draft()] }))).toBe(decisionsKey(practiceRun({ drafts: [draft()] })))
  })

  it('changes when a person approves or rejects a draft, and when a decision stops covering its text', () => {
    const waiting = decisionsKey(practiceRun({ drafts: [draft()] }))
    const approved = decisionsKey(practiceRun({ drafts: [draft({ decision: decided('2026-11-30T07:54:00Z') })] }))
    expect(approved).not.toBe(waiting)
    expect(decisionsKey(practiceRun({ drafts: [draft({ decision: decided('2026-11-30T07:54:00Z', 'changed') })] }))).not.toBe(approved)
    expect(decisionsKey(practiceRun({ drafts: [draft({ decision: decided('2026-11-30T07:58:00Z') })] }))).not.toBe(approved)
  })

  it('changes when a person confirms an explanation the agent gave', () => {
    const pending = decisionsKey(practiceRun({ explained: [explained(null)] }))
    expect(decisionsKey(practiceRun({ explained: [explained({ current: true, at: '2026-11-30T07:55:00Z' })] }))).not.toBe(pending)
  })
})
