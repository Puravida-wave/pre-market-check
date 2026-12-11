import { describe, expect, it } from 'vitest'
import { ApiError, CODE } from './errors'
import { fields, listOf, text, wordOf, wrong } from './read'

const reason = (run: () => unknown): ApiError => {
  try {
    run()
  } catch (error) {
    if (error instanceof ApiError) return error
  }
  throw new Error('Nothing was refused.')
}

describe('the edge reads what the server sent and never fills in what it left out', () => {
  it('refuses a field of the wrong kind, and names it, so a person can tell the engineer', () => {
    const refused = reason(() => fields({ day: 7 }, 'the morning').text('day'))
    expect(refused).toMatchObject({ status: 502, code: CODE.badResponse })
    expect(refused.message).toContain('the morning.day should be text')
  })

  it('refuses a required key that is missing: there is no default for it', () => {
    expect(reason(() => fields({}, 'the board').count('markets')).message).toContain('the board.markets should be a number')
    expect(reason(() => fields({}, 'the board').flag('ok')).message).toContain('should be true or false')
    expect(reason(() => fields({}, 'the board').texts('owners')).message).toContain('should be a list')
  })

  it('keeps a null where the contract allows it, and still refuses a key that is left out', () => {
    expect(fields({ cost: null }, 'a run').countOrNull('cost')).toBeNull()
    expect(fields({ part: null }, 'the desk').nullable('part', text)).toBeNull()
    expect(reason(() => fields({}, 'the desk').nullable('part', text)).message).toContain('the desk.part')
  })

  it('lets a key the contract marks optional be absent or null, as nothing, and reads it when it is there', () => {
    const f = fields({ unit: null, why: 'a reason' }, 'a limit')
    expect([f.maybeText('unit'), f.maybeText('missing'), f.maybeText('why')]).toEqual([undefined, undefined, 'a reason'])
    expect(f.oneOrNull('missing', text)).toBeNull()
  })

  it('reads a list row by row, and says which row is wrong', () => {
    expect(listOf(text)(['a', 'b'], 'names')).toEqual(['a', 'b'])
    expect(reason(() => listOf(text)(['a', 3], 'names')).message).toContain('names[1] should be text')
  })

  it('refuses a word it has no meaning for, rather than guessing', () => {
    const state = wordOf('hold', 'trade')
    expect(state('hold', 'the decision')).toBe('hold')
    expect(reason(() => state('wait', 'the decision')).message).toContain('one of hold, trade')
  })

  it('says which word it does not know, and that the page may be older than the server, so that a person knows to reload it', () => {
    const state = wordOf('hold', 'trade')
    expect(reason(() => state('wait', 'the decision')).message).toBe(
      'The server\'s answer is not in the shape this page expects: the decision should be one of hold, trade, and it is "wait". This page may be older than the server: reload it.',
    )
    expect(reason(() => state(undefined, 'the decision')).message).toContain('and it is missing')
  })

  it('refuses a number that is not a finite number: a figure is never made up for it', () => {
    expect(reason(() => fields({ n: Number.NaN }, 'the totals').count('n')).message).toContain('a number')
    expect(reason(() => wrong('the totals.n', 'a number')).status).toBe(502)
  })
})
