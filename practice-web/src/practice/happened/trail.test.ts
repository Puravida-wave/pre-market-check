import { describe, expect, it } from 'vitest'
import { event, practiceFacts, practiceRun } from '../test/practiceFixtures'
import { happenedFor } from '.'
import { trailFor, trailOf } from './trail'

const events = [
  event(1, 'Read inputs/practice/risk_instruction_changes.csv', { kind: 'read', actor: 'systems-connectivity' }),
  event(2, 'Read inputs/practice/borrow_check.csv', { kind: 'read', actor: 'prices-positions' }),
  event(3, 'Write runs/practice/findings.json', { kind: 'write' }),
  event(4, 'cat inputs/practice/position_epsilon.csv', { kind: 'command', actor: 'prices-positions' }),
  event(5, 'Edit inputs/practice/position_epsilon.csv', { kind: 'blocked', blocked: true, detail: 'That file is the client\'s.' }),
  event(6, 'Read inputs/other/position_epsilon.csv', { kind: 'read', scenario: 'other_day' } as never),
]

describe('the trail of the agent on the files a finding cites', () => {
  it('lists the calls that touched those files, in order, with who made them', () => {
    const steps = trailOf(events, 'practice', ['position_epsilon.csv', 'risk_instruction_changes.csv'])
    expect(steps.map((s) => [s.seq, s.who, s.word])).toEqual([[1, 'systems-connectivity', 'Read'], [4, 'prices-positions', 'Ran'], [5, 'Claude Code', 'Blocked']])
    expect(steps[0]!.text).toBe('Read inputs/practice/risk_instruction_changes.csv')
    expect(steps.map((s) => s.blocked)).toEqual([false, false, true])
  })

  it('knows a file by its name, whether the citation gave a path or not, and leaves out other days and other files', () => {
    expect(trailOf(events, 'practice', ['inputs/practice/borrow_check.csv']).map((s) => s.seq)).toEqual([2])
    expect(trailOf(events, 'other_day', ['position_epsilon.csv']).map((s) => s.seq)).toEqual([6])
    expect(trailOf(events, 'practice', ['alerts_check.csv'])).toEqual([])
    expect(trailOf(events, 'practice', [])).toEqual([])
  })

  it('keeps the last twelve calls', () => {
    const many = Array.from({ length: 20 }, (_, i) => event(i + 1, `Read inputs/practice/borrow_check.csv ${i}`, { kind: 'read' }))
    const steps = trailOf(many, 'practice', ['borrow_check.csv'])
    expect(steps).toHaveLength(12)
    expect(steps[0]!.seq).toBe(9)
  })

  it('is the trail of the flags in chapter 4, from the files their cards cite', () => {
    const facts = practiceFacts({ run: practiceRun(), activity: events })
    const steps = trailFor(4, 3, facts, happenedFor(4, 3, facts))
    expect(steps?.map((s) => s.seq)).toEqual([1, 4, 5])
  })

  it('is the trail of London\'s finding in chapter 6, from the files it cites, and none for a task that is not about a finding', () => {
    const london = { finding_id: 'F-12', title: 'XLON_MD_Primary critical feed alert', state: 'discrepancy' as const, item_ids: ['5:XLON_MD_Primary'], facts: ['Critical alert 07:42 (borrow_check.csv:2)'] }
    const facts = practiceFacts({ run: practiceRun({ findings: { findings: [london] } }), activity: events })
    expect(trailFor(6, 1, facts, happenedFor(6, 1, facts))?.map((s) => s.seq)).toEqual([2])
    expect(trailFor(6, 2, facts, happenedFor(6, 2, facts))).toBeNull()
    expect(trailFor(1, 2, facts, happenedFor(1, 2, facts))).toBeNull()
    expect(trailFor(6, 1, practiceFacts({ run: practiceRun() }), { todo: 'x' })).toEqual([])
  })
})
