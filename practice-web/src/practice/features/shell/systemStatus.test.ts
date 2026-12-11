import { describe, expect, it } from 'vitest'
import { longDate } from '../../../shared/lib/format'
import { systemStatus } from '../../../shared/lib/systemStatus'

describe('what the top bar says about the system', () => {
  const job = { name: 'London', at: '07:00', steps: ['run'] }
  const set = (next: { job: string; at: string; local?: string }[]) => ({ jobs: [job], next, is_example: false })

  it('says no schedule yet when no job is set, or only the example is', () => {
    expect(systemStatus(null)).toBe('No schedule yet')
    expect(systemStatus({ jobs: [], next: [], is_example: false })).toBe('No schedule yet')
    expect(systemStatus({ ...set([{ job: 'London', at: '2026-12-01T07:00:00Z' }]), is_example: true })).toBe('No schedule yet')
  })

  it('says it runs by itself and when next, before which market, in the time of the schedule', () => {
    expect(systemStatus(set([{ job: 'London', at: '2026-12-01T07:00:00Z' }]))).toBe('Runs by itself · next 07:00 before London')
    expect(systemStatus(set([{ job: 'London', at: '2026-06-01T06:00:00Z', local: 'Mon 1 Jun 07:00 BST' }]))).toBe('Runs by itself · next 07:00 before London')
    expect(systemStatus(set([{ job: 'Before the first open', at: '2026-12-01T06:00:00Z' }]))).toBe('Runs by itself · next 06:00 before the first open')
  })

  it('says it runs by itself when jobs are set but no next run is known', () => {
    expect(systemStatus(set([]))).toBe('Runs by itself')
  })
})

describe('the date of the morning', () => {
  it('is written in full from the trading date', () => {
    expect(longDate('2026-11-04')).toBe('Wednesday 4 November 2026')
    expect(longDate('2026-12-25')).toBe('Friday 25 December 2026')
    expect(longDate(null)).toBe('')
    expect(longDate('soon')).toBe('')
  })
})
