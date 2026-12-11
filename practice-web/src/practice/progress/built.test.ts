import { describe, expect, it } from 'vitest'
import type { Check, RunState } from '../../shared/api/types'
import { borrowLimit, checks, event, practiceFacts, practiceRun, recheckSetting } from '../test/practiceFixtures'
import { answerKeyOf, decisionOf, failingCitations, passingCitations } from '../test/runState'
import { GUARANTEES, allEarned, builtSummary, earned } from './built'

const facts = (patch = {}) => practiceFacts(patch)
const run = (patch: Partial<RunState> = {}) => ({ run: practiceRun(patch) })

const finding = (citations: { file: string; line: number }[]) => ({ finding_id: 'F1', title: 'Barclays over-approval', state: 'discrepancy' as const, owner: 'Financing', citations })
const cited = { findings: [finding([{ file: 'borrow_check.csv', line: 6 }])] }
const key = answerKeyOf()
const decided = decisionOf()
const draft = { name: 'Broker.md', owner: 'Broker', text: 't', sha256: 's', blocked: [], out_of_date_note: null, out_of_date_detail: [], marks: null, decision: decided }
const ruleIn = (expected: string): Check[] => checks.map((c) => (c.check_id === '3' ? { ...c, items: c.items.map((i) => (i.item_id === '3:J.P. Morgan' ? { ...i, state: 'discrepancy' as const, expected, notes: '' } : i)) } : c))

describe('built so far', () => {
  it('lists the seven guarantees in the order of the rail', () => {
    expect(GUARANTEES.map((g) => g.label)).toEqual([
      'Shows what it read', 'Blanks never become zero', 'Sums in code, your limit', 'Every claim has a source', "Can't approve or send", 'Numbers rechecked, you decide', 'Scored against your answers',
    ])
  })

  it('earns nothing before anything has happened', () => {
    expect(Object.values(earned(facts())).some(Boolean)).toBe(false)
    expect(builtSummary(earned(facts()))).toBe('0 of 7 ticked')
  })

  it('earns "shows what it read" from a run, never from a click', () => {
    expect(earned(facts(run())).read).toBe(true)
    expect(earned(facts(run({ checks: [] }))).read).toBe(false)
  })

  it('earns "blanks never become zero" only with chapter 2\'s own work too: a run that shows UBS blank, and the recheck saved under a name', () => {
    const settings = [recheckSetting(10)]
    expect(earned(facts(run())).blanks).toBe(false)   // any engine run has UBS missing evidence: that alone is not the chapter's work
    expect(earned(facts({ settings })).blanks).toBe(false)
    expect(earned(facts({ ...run(), settings })).blanks).toBe(true)
    expect(earned(facts({ ...run(), settings: [recheckSetting(10, '')] })).blanks).toBe(false)   // chosen with no name
    expect(earned(facts({ ...run(), settings: [recheckSetting(null)] })).blanks).toBe(false)
  })

  it('does not earn the blank rule when UBS is not missing evidence', () => {
    const answered = checks.map((c) => (c.check_id === '3' ? { ...c, items: c.items.map((i) => (i.item_id === '3:UBS' ? { ...i, state: 'completed' as const } : i)) } : c))
    expect(earned(facts({ ...run({ checks: answered }), settings: [recheckSetting(10)] })).blanks).toBe(false)
  })

  it('earns "sums in code" only when a person set the limit and the borrow check shows it', () => {
    const settings = [borrowLimit(0.85)]
    expect(earned(facts({ ...run(), settings })).sums).toBe(false)
    expect(earned(facts({ ...run({ checks: ruleIn('approved borrow of at least 0.85 of requested') }), settings: [borrowLimit(null)] })).sums).toBe(false)
    expect(earned(facts({ ...run({ checks: ruleIn('approved borrow of at least 0.85 of requested') }), settings })).sums).toBe(true)
    expect(earned(facts({ ...run({ checks: ruleIn('approved borrow of at least 0.9 of requested') }), settings })).sums).toBe(false)
  })

  it('earns "every claim has a source" when the agent\'s run has findings and each one names a file and a line, whatever the helpers\' files say', () => {
    expect(earned(facts()).sources).toBe(false)
    expect(earned(facts(run())).sources).toBe(false)
    expect(earned(facts(run({ findings: { findings: [] } }))).sources).toBe(false)
    expect(earned(facts(run({ findings: cited }))).sources).toBe(true)
    expect(earned(facts(run({ findings: { findings: [...cited.findings, finding([])] } }))).sources).toBe(false)
  })

  it('earns "can\'t approve or send" from one blocked call in the activity log', () => {
    expect(earned(facts({ activity: [event(1, 'ls')] })).locked).toBe(false)
    expect(earned(facts({ activity: [event(1, 'ls'), event(2, 'approve', { blocked: true, kind: 'blocked' })] })).locked).toBe(true)
  })

  it('earns "numbers rechecked" when the number check passed and a decision has a name', () => {
    expect(earned(facts(run({ citation_check: passingCitations(), drafts: [draft] }))).rechecked).toBe(true)
    expect(earned(facts(run({ citation_check: failingCitations(['0.5 is not in the file.']), drafts: [draft] }))).rechecked).toBe(false)
    expect(earned(facts(run({ citation_check: passingCitations(), drafts: [{ ...draft, decision: null }] }))).rechecked).toBe(false)
    expect(earned(facts(run({ citation_check: passingCitations(), drafts: [{ ...draft, decision: { ...decided, by: '  ' } }] }))).rechecked).toBe(false)
  })

  it('earns "scored" only for a scorecard from a run that has the agent\'s findings, against an answer key', () => {
    const scorecard = { text: '', lines: [] }
    expect(earned(facts({ ...run({ scorecard, findings: cited }), answerKey: null })).scored).toBe(false)
    expect(earned(facts({ ...run({ findings: cited }), answerKey: key })).scored).toBe(false)
    expect(earned(facts({ ...run({ scorecard }), answerKey: key })).scored).toBe(false)   // scored with no run to score: nothing was scored
    expect(earned(facts({ ...run({ scorecard, findings: { findings: [] } }), answerKey: key })).scored).toBe(false)
    expect(earned(facts({ ...run({ scorecard, findings: cited }), answerKey: key })).scored).toBe(true)
  })

  it('says "All seven ticked" only when all seven are earned', () => {
    const all = facts({
      ...run({ citation_check: passingCitations(), drafts: [draft], scorecard: { text: '', lines: [] }, findings: cited, checks: ruleIn('approved borrow of at least 0.85 of requested') }),
      settings: [borrowLimit(0.85), recheckSetting(10)], activity: [event(1, 'x', { blocked: true, kind: 'blocked' })], answerKey: key,
    })
    expect(allEarned(all)).toBe(true)
    expect(builtSummary(earned(all))).toBe('All seven ticked')
    expect(allEarned({ ...all, settings: [borrowLimit(0.85)] })).toBe(false)
    expect(builtSummary(earned({ ...all, settings: [borrowLimit(0.85)] }))).toBe('6 of 7 ticked')
  })
})
