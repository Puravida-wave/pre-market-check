import { describe, expect, it } from 'vitest'
import { against, runAgainstLimits } from './usage'

describe('what a run used, against what it was allowed, in the figures the server sent', () => {
  it('prints the cost as the server wrote it: nothing is rounded, padded or given a dollar sign', () => {
    const allowed = { turns: null, time: null, usd: null }
    expect(['$2.30', '2.3', '$1.2345'].map((cost) => runAgainstLimits({ turns: null, time: null, cost }, allowed))).toEqual([
      'turns not recorded, time not recorded, $2.30 (the limit is not recorded)',
      'turns not recorded, time not recorded, 2.3 (the limit is not recorded)',
      'turns not recorded, time not recorded, $1.2345 (the limit is not recorded)',
    ])
  })

  it('says "not recorded" for a figure the record does not hold, never 0 and never blank', () => {
    expect(against(null, 100, 'turns', 'turns')).toBe('turns not recorded')
    expect(runAgainstLimits({ turns: null, time: null, cost: null }, { turns: 100, time: '30 min', usd: '$10.00' })).toBe(
      'turns not recorded, time not recorded, cost not recorded',
    )
  })

  it('keeps a real 0 as 0: a run that used no turn is not a run with no record', () => {
    expect(against('0', 100, 'turns', 'turns')).toBe('0 of 100 turns')
  })

  it('says the limit is not recorded when only the limit is missing, and still gives what was used', () => {
    expect(runAgainstLimits({ turns: 41, time: '12 min', cost: '$2.33' }, { turns: null, time: null, usd: null })).toBe(
      '41 turns (the limit is not recorded), 12 min (the limit is not recorded), $2.33 (the limit is not recorded)',
    )
  })

  it('puts each figure against its own limit, in the server\'s own words and unit: 41 of 100 turns, 12 min of 30 min, $2.33 of $10.00', () => {
    expect(runAgainstLimits({ turns: 41, time: '12 min', cost: '$2.33' }, { turns: 100, time: '30 min', usd: '$10.00' })).toBe(
      '41 of 100 turns, 12 min of 30 min, $2.33 of $10.00',
    )
  })
})
