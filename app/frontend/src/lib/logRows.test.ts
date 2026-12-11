import { describe, expect, it } from 'vitest'
import { aRow, MORNING } from '../test/logRows'
import { detailWords, MARK_OF, readOf, rowTime } from './logRows'

const rowN = (n: number) => {
  const found = MORNING.find((one) => one.n === n)
  if (found === undefined) throw new Error(`The sample day has no row ${n}.`)
  return found
}

describe('the words of a row of the log', () => {
  it('writes a time as hours, minutes and seconds in UTC, and has none for a row with no time or a time it cannot read', () => {
    expect(rowTime('2026-11-04T07:45:02Z')).toBe('07:45:02')
    expect(rowTime(null)).toBeNull()
    expect(rowTime('a quarter to eight')).toBeNull()
  })

  it('has one mark for who did a row: the server says code, ai or person, and the page says Code, AI or Person', () => {
    expect(MARK_OF).toEqual({ code: 'code', ai: 'agent', person: 'person' })
  })

  it('takes a part of the detail as the server gave it, and null for a part or a whole detail the server left out', () => {
    expect(detailWords(rowN(1), 'target')).toBe('inputs/practice/alerts_check.csv')
    expect(detailWords(rowN(3), 'guard')).toBeNull()
    expect(detailWords(aRow({ n: 9, at: null, text: 'No detail.' }), 'action')).toBeNull()
  })

  it('takes what the row read as it arrived, and null when nothing was kept', () => {
    expect(readOf(aRow({ n: 9, at: null, text: 'No detail.' }))).toBeNull()
    const detail = { action: null, target: null, guard: null, receipt: null, used_in: null, read: { file: 'a.csv' } }
    expect(readOf(aRow({ n: 9, at: null, text: 'A read.', detail }))).toEqual({ file: 'a.csv' })
  })
})
