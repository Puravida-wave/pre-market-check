import { describe, expect, it } from 'vitest'
import type { Check, CheckItem, RunState } from '../../../shared/api/types'
import { makeRun } from '../../test/runState'
import { flaggedWithChecks, itemSentence, rawLines, sourcesOf, subjectOf } from './items'

const item = (patch: Partial<CheckItem> & Pick<CheckItem, 'item_id' | 'state' | 'observed'>): CheckItem => ({ evidence: [], rule: null, incident: false, ids: {}, ...patch })
const check = (id: string, name: string, items: CheckItem[]): Check => ({ check_id: id, name, stream: 'x', state: 'completed', summary: '', items })
const runWith = (...checks: Check[]): RunState => makeRun(undefined, { checks })

const UBS = item({ item_id: '3:UBS', state: 'missing_evidence', observed: 'requested 42000000, approved is empty (no response)', scope: { type: 'broker', value: 'UBS', region: undefined }, evidence: [{ file: 'borrow_check.csv', line: 5, fields: {} }] })
const JPM = item({ item_id: '3:J.P. Morgan', state: 'discrepancy', observed: 'approved 61200000 of requested 76500000 (ratio 0.800)', scope: { type: 'broker', value: 'J.P. Morgan' } })
const QTG = item({
  item_id: '1:7203.T', state: 'known_explanation', observed: 'qtg 2895.5, bbg 2895.5 (0.0 bps), reu 2895.0 (1.7 bps), date 2026-11-02 (expected 2026-11-02)',
  scope: { type: 'security', value: '7203.T', region: 'APAC' },
  evidence: [{ file: 'close_price_check.csv', line: 7, fields: {} }, { file: 'trading_hours.csv', line: 7, fields: {} }],
})

describe('the thing an item is about', () => {
  it('is the name in its scope: the bank, the market, the instrument or the signal, with no "3:" in front', () => {
    expect(subjectOf(UBS)).toEqual({ name: 'UBS', region: '' })
    expect(subjectOf(QTG)).toEqual({ name: '7203.T', region: 'APAC' })
  })

  it('falls back to the id without its check number when the scope is missing', () => {
    expect(subjectOf(item({ item_id: '3:Morgan Stanley', state: 'completed', observed: '' })).name).toBe('Morgan Stanley')
    expect(subjectOf(item({ item_id: '9:ALPHA_CARRY_04:APAC', state: 'completed', observed: '', scope: 'text' })).name).toBe('ALPHA_CARRY_04:APAC')
  })
})

describe('one readable sentence for an item', () => {
  const borrow = check('3', 'Borrow', [UBS, JPM])

  it('tells a borrow item with no answer: what was asked, and that the bank has not answered', () => {
    expect(itemSentence(borrow, UBS)).toBe('Asked 42,000,000. No approved amount yet: UBS has not answered.')
  })

  it('tells a borrow item with an answer: what was asked, what was approved, and the ratio to two decimals', () => {
    expect(itemSentence(borrow, JPM)).toBe('Asked 76,500,000. Approved 61,200,000, which is 0.80 of what was asked.')
  })

  it('keeps what a check of another shape observed, and does not explain what qtg, bbg or reu mean', () => {
    const says = itemSentence(check('1', 'Close prices', [QTG]), QTG)
    expect(says).toBe('qtg 2895.5, bbg 2895.5 (0.0 bps), reu 2895.0 (1.7 bps), date 2026-11-02 (expected 2026-11-02)')
  })

  it('marks big numbers in thousands and gives the phases of a market in plain words', () => {
    const xlon = item({ item_id: '14:XLON', state: 'not_yet_due', observed: 'XLON: pre_open, 30 min to open', scope: { type: 'exchange', value: 'XLON' } })
    expect(itemSentence(check('14', 'Post-open optimiser', [xlon]), xlon)).toBe('XLON: before the open, 30 min to open')
    const big = item({ item_id: '5:X', state: 'discrepancy', observed: 'value 1234567 against 2000000' })
    expect(itemSentence(check('5', 'Alerts', [big]), big)).toBe('value 1,234,567 against 2,000,000')
  })

  it('never changes a number that is part of a name: RI-000783 and CHG-20261104-0003 stay as the engine wrote them', () => {
    const ri = item({ item_id: '6b:RI-000783', state: 'known_explanation', observed: 'instruction RI-000783 (Rejected, ticket RISK-1044): linked change(s) rejected: CHG-20261104-0003, amount 1500000' })
    expect(itemSentence(check('6b', 'Risk instructions', [ri]), ri)).toBe('instruction RI-000783 (Rejected, ticket RISK-1044): linked change(s) rejected: CHG-20261104-0003, amount 1,500,000')
  })

  it('does not take a borrow shape for another check that happens to say the same words', () => {
    expect(itemSentence(check('9', 'Alpha strength', [UBS]), UBS)).toBe('requested 42,000,000, approved is empty (no response)')
  })
})

describe('where an item came from, and the code\'s own words', () => {
  it('lists each file and line once, as separate entries', () => {
    expect(sourcesOf(QTG)).toEqual([{ file: 'close_price_check.csv', line: 7 }, { file: 'trading_hours.csv', line: 7 }])
    const twice = item({ item_id: '1:A', state: 'discrepancy', observed: '', evidence: [{ file: 'a.csv', line: 2, fields: {} }, { file: 'a.csv', line: 2, fields: {} }] })
    expect(sourcesOf(twice)).toEqual([{ file: 'a.csv', line: 2 }])
  })

  it('keeps the engine\'s own line: state and id, what it observed, what it expected, and the files, for a developer', () => {
    const lines = rawLines({ ...UBS, expected: 'an approved amount above 0 from every broker that was asked' })
    expect(lines).toEqual(['missing_evidence 3:UBS', 'requested 42000000, approved is empty (no response)', 'expected: an approved amount above 0 from every broker that was asked', 'borrow_check.csv:5'])
  })
})

describe('the items to look at, in the order to look at them', () => {
  it('puts a check that could not run, a discrepancy and a missing answer first, then a known explanation, and leaves out the rest', () => {
    const run = runWith(
      check('1', 'Close prices', [QTG, item({ item_id: '1:ok', state: 'completed', observed: '' })]),
      check('3', 'Borrow', [UBS, JPM]),
      check('7', 'Tyburn health', [item({ item_id: '7:XHKG', state: 'not_yet_due', observed: '' })]),
      check('9', 'Alpha strength', [item({ item_id: '9:A', state: 'technical_failure', observed: 'could not read' })]),
    )
    expect(flaggedWithChecks(run).map((l) => `${l.item.state}:${l.item.item_id}`)).toEqual(['technical_failure:9:A', 'discrepancy:3:J.P. Morgan', 'missing_evidence:3:UBS', 'known_explanation:1:7203.T'])
    expect(flaggedWithChecks(run)[1]!.check.name).toBe('Borrow')
    expect(flaggedWithChecks(null)).toEqual([])
  })
})
