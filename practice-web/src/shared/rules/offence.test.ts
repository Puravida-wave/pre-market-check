// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { exceptionPaths } from './offence'

const BY = 'by Ada Lovelace on 2026-12-08'

describe('an exception is somebody\'s, on a day', () => {
  it('names the file when the reason is of three words or more and ends in a named person and a day', () => {
    expect(exceptionPaths([`lib/a.ts: kept for three words, ${BY}`])).toEqual(['lib/a.ts'])
  })

  it('refuses a reason that is short, one without a person, one without a day, a team, an agent and a day that is not one', () => {
    const refused = [
      'lib/a.ts: later',
      `lib/a.ts: kept, ${BY}`,
      'lib/a.ts: kept for three words',
      'lib/a.ts: kept for three words by the team on 2026-12-08',
      'lib/a.ts: kept for three words, by Team on 2026-12-08',
      'lib/a.ts: kept for three words, by Claude on 2026-12-08',
      'lib/a.ts: kept for three words, by Ada Lovelace on 2026-13-40',
      'lib/a.ts: kept for three words, by Ada Lovelace on 2026-02-30',
      'lib/a.ts: kept for three words, by Ada Lovelace',
      ` : kept for three words, ${BY}`,
    ]
    for (const entry of refused) {
      expect(() => exceptionPaths([entry]), entry).toThrow('a named person and a day')
    }
  })
})
