import { describe, expect, it } from 'vitest'
import { latestDecision, type Decided } from './latestDecision'

const decided = (decision: string, by: string, recorded: string, market = 'XLON'): Decided => (
  { market, decision, by, at: '2026-11-04T07:45:00Z', recorded_at: recorded }
)

describe('the latest hold or trade on a market', () => {
  it('is the last the server recorded, when two were recorded in the same second', () => {
    const both = [decided('hold', 'Tom Baker', '2026-11-04T07:50:00Z'), decided('trade', 'Ola Trader', '2026-11-04T07:50:00Z')]
    expect(latestDecision(both, 'XLON')?.decision).toBe('trade')
  })

  it('is the last the server recorded, even when its time could not be read', () => {
    const both = [decided('hold', 'Tom Baker', '2026-11-04T07:50:00Z'), decided('trade', 'Ola Trader', '')]
    expect(latestDecision(both, 'XLON')?.decision).toBe('trade')
  })

  it('is of that market only, and none when the market has none or the list could not be read', () => {
    const list = [decided('hold', 'Tom Baker', '2026-11-04T07:50:00Z'), decided('trade', 'Ola Trader', '2026-11-04T07:51:00Z', 'XETR')]
    expect(latestDecision(list, 'XLON')?.by).toBe('Tom Baker')
    expect(latestDecision(list, 'XNYS')).toBeNull()
    expect(latestDecision(null, 'XLON')).toBeNull()
  })
})
