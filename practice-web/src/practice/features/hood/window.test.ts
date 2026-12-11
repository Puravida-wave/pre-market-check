import { describe, expect, it } from 'vitest'
import { windowOf } from './window'

const lines = Array.from({ length: 30 }, (_, i) => `line ${i + 1}`)

describe('the lines of a piece of code worth showing', () => {
  it('marks each matching line and keeps two either side', () => {
    const rows = windowOf(lines, /line 10$/)
    expect(rows.map((r) => (r.gap ? '…' : r.n))).toEqual([8, 9, 10, 11, 12])
    expect(rows.filter((r) => !r.gap && r.hit).map((r) => !r.gap && r.n)).toEqual([10])
  })

  it('folds the stretch between two marked lines into a gap, and joins lines that touch', () => {
    expect(windowOf(lines, /line (5|20)$/).map((r) => (r.gap ? '…' : r.n))).toEqual([3, 4, 5, 6, 7, '…', 18, 19, 20, 21, 22])
    expect(windowOf(lines, /line (5|8)$/).map((r) => (r.gap ? '…' : r.n))).toEqual([3, 4, 5, 6, 7, 8, 9, 10])
  })

  it('stays inside the file at its edges', () => {
    expect(windowOf(lines, /line 1$/).map((r) => (r.gap ? '…' : r.n))).toEqual([1, 2, 3])
    expect(windowOf(lines, /line 30$/).map((r) => (r.gap ? '…' : r.n))).toEqual([28, 29, 30])
  })

  it('shows the top of the file when nothing is marked or nothing matches', () => {
    expect(windowOf(lines, null)).toHaveLength(14)
    expect(windowOf(lines, /nothing like this/).every((r) => !r.gap && !r.hit)).toBe(true)
    expect(windowOf([], /x/)).toEqual([])
  })

  it('stops at forty rows', () => {
    const many = Array.from({ length: 400 }, (_, i) => `hit ${i}`)
    expect(windowOf(many.map((l, i) => (i % 10 === 0 ? l : 'no')), /hit/).length).toBeLessThanOrEqual(41)
  })
})
