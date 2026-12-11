import { describe, expect, it } from 'vitest'
import { aRow, MORNING } from '../../test/logRows'
import type { LogRow } from '../../api/logs'
import { narrowRows } from './narrow'
import { stepChipWords, stepWords } from './rowWords'
import { toneOf, type Tone } from './resultTone'
import { sourceOf } from './sourceOf'

describe('the words of a row of the log', () => {
  it('writes a step as its number in two digits and its name, and has none for a row that belongs to no step', () => {
    expect(stepWords({ n: 8, name: 'Helpers' })).toBe('08 Helpers')
    expect(stepWords({ n: 12, name: 'Judges' })).toBe('12 Judges')
    expect(stepWords(null)).toBeNull()
    expect(stepChipWords({ n: 8, name: 'Helpers' })).toBe('Step 08 · Helpers')
  })
})

describe('the file a row says it was read from', () => {
  it.each([
    ['a file and a line', { file: 'inputs/practice/alerts_check.csv', line: 3 }, { file: 'inputs/practice/alerts_check.csv', line: 3 }],
    ['a file and no line', { file: 'inputs/practice/alerts_check.csv' }, { file: 'inputs/practice/alerts_check.csv', line: null }],
    ['a line that is not a number', { file: 'a.csv', line: '3' }, { file: 'a.csv', line: null }],
  ])('takes %s as they are', (_, read, source) => {
    expect(sourceOf(read)).toEqual(source)
  })

  it.each([
    ['a line and no file', { line: 3 }],
    ['a file that is not text', { file: 4 }],
    ['text', 'inputs/practice/alerts_check.csv'],
    ['a list', ['a.csv']],
    ['nothing', null],
  ])('has no source to open for %s', (_, read) => {
    expect(sourceOf(read)).toBeNull()
  })
})

describe('the tone of a result', () => {
  it.each<[string, Tone]>([
    ['ok', 'good'], ['ON TIME', 'good'], ['allowed', 'good'], ['passed', 'good'],
    ['discrepancy', 'warn'], ['waiting', 'warn'], ['missing evidence', 'info'],
    ['flagged', 'bad'], ['failed', 'bad'], ['blocked', 'bad'], ['known explanation', 'known'],
  ])('colours %s as %s, without regard to capitals', (result, tone) => {
    expect(toneOf(result)).toBe(tone)
  })

  it("leaves a word it has no colour for plain, because it is still shown in the server's words", () => {
    expect(toneOf('a word the server added later')).toBe('plain')
  })
})

describe('narrowing the rows', () => {
  const rowN = (rows: readonly LogRow[], n: number) => rows.filter((one) => one.n === n)

  it('keeps the rows the server gave as they were, and gives back those that answer in their order', () => {
    const before = MORNING.map((one) => one.n)
    expect(narrowRows(MORNING, 'ai', '').map((one) => one.n)).toEqual([3, 4])
    expect(MORNING.map((one) => one.n)).toEqual(before)
  })

  it("looks in a row's step name and result, and in the target of its detail, as well as its words", () => {
    expect(narrowRows(MORNING, 'all', 'load inputs').map((one) => one.n)).toEqual([1])
    expect(narrowRows(MORNING, 'all', 'discrepancy').map((one) => one.n)).toEqual([2])
    expect(narrowRows(MORNING, 'all', 'platform support').map((one) => one.n)).toEqual([4])
  })

  it('finds nothing of a row that has no part to look in but its words, unless its words say it', () => {
    const plain = [aRow({ n: 1, at: null, text: 'Alpha.' })]
    expect(rowN(narrowRows(plain, 'all', 'beta'), 1)).toEqual([])
    expect(rowN(narrowRows(plain, 'all', 'ALPHA'), 1)).toHaveLength(1)
  })
})
