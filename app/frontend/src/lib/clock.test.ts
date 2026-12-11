import { describe, expect, it } from 'vitest'
import { clockOf } from './clock'

describe('the page\'s own clock', () => {
  it('says the time of an event of the page as HH:MM:SS UTC, never the computer\'s time zone', () => {
    expect(clockOf(Date.UTC(2026, 11, 10, 8, 5, 9))).toBe('08:05:09')
    expect(clockOf(Date.UTC(2026, 11, 10, 23, 59, 59))).toBe('23:59:59')
  })
})
