import { describe, expect, it } from 'vitest'
import { ruleEntry } from './trace'

describe('the rule that gave an item its state', () => {
  it('says which rule fired and what it was given, in words', () => {
    const entry = ruleEntry({ name: 'not_yet_due', inputs: { market: 'XNAS', opens: '14:30', now: '07:45' } })
    expect(entry.term).toBe('Rule that fired')
    expect(entry.meaning).toBe('not yet due. It was given: market XNAS, opens 14:30, now 07:45. The first rule that matches decides the state.')
  })

  it('writes an input that is not text as it is, and copes with no inputs', () => {
    expect(ruleEntry({ name: 'missing_evidence', inputs: { cells: ['approved'], blank: true } }).meaning).toContain('cells ["approved"], blank true')
    expect(ruleEntry({ name: 'completed', inputs: {} }).meaning).toBe('completed. The first rule that matches decides the state.')
  })
})
