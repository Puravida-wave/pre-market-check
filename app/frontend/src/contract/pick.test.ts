import { describe, expect, it } from 'vitest'
import { textsAt, valuesAt } from './test/pick'

const answer = {
  day: 'practice',
  run: null,
  markets: [{ name: 'London', blockers: [{ owner: 'Platform Support', line: 2 }, { owner: '' }] }, { name: 'Tokyo', blockers: [] }, { name: 'London' }],
  roles: { analyst: { label: 'Analyst' }, trader: { label: 'Trader' } },
}

describe('a fact read out of an answer by its path', () => {
  it('is the value under a key, and under a key of a key', () => {
    expect(valuesAt(answer, 'day')).toEqual(['practice'])
    expect(valuesAt(answer, 'roles.analyst.label')).toEqual(['Analyst'])
  })

  it('walks each row of a list, and each row of a list in a row', () => {
    expect(valuesAt(answer, 'markets[].name')).toEqual(['London', 'Tokyo', 'London'])
    expect(valuesAt(answer, 'markets[].blockers[].line')).toEqual([2])
  })

  it('takes the first row of a list when a step ends in [0], and nothing from a list with no row', () => {
    expect(valuesAt(answer, 'markets[0].name')).toEqual(['London'])
    expect(valuesAt(answer, 'markets[0].blockers[0].owner')).toEqual(['Platform Support'])
    expect(valuesAt(answer, 'markets[1].blockers[0].owner')).toEqual([])
    expect(valuesAt(answer, 'day[0]')).toEqual([])
  })

  it('walks each value of an object whose keys are data', () => {
    expect(valuesAt(answer, 'roles{}.label')).toEqual(['Analyst', 'Trader'])
  })

  it('is nothing for a key that is not there, a null, and a walk over what is not a list or an object', () => {
    expect(valuesAt(answer, 'nothing.here')).toEqual([])
    expect(valuesAt(answer, 'run.run_id')).toEqual([])
    expect(valuesAt(answer, 'day[]')).toEqual([])
    expect(valuesAt(answer, 'day{}')).toEqual([])
  })

  it('gives the texts once each, without the blank ones and without what is not text', () => {
    expect(textsAt(answer, 'markets[].name')).toEqual(['London', 'Tokyo'])
    expect(textsAt(answer, 'markets[].blockers[].owner')).toEqual(['Platform Support'])
    expect(textsAt(answer, 'markets[].blockers[].line')).toEqual([])
  })
})
