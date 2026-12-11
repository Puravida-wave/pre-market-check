import { describe, expect, it } from 'vitest'
import { TEAM } from '../test/agents'
import { countWords, handedWords, listedWords, noCallWords } from './agentWords'

const [CHIEF, SYSTEMS, , RISK, , JUDGE] = TEAM
if (CHIEF === undefined || SYSTEMS === undefined || RISK === undefined || JUDGE === undefined) throw new Error('The sample team has six agents.')

describe('the words of a table of the agents', () => {
  it('lists the tools or skills the server gave, in its order, and says none for an empty list', () => {
    expect(listedWords(['Read', 'Grep', 'Glob'])).toBe('Read, Grep, Glob')
    expect(listedWords([])).toBe('none')
  })

  it('prints a count as the server gave it, 0 included, and leaves a count that is null as null', () => {
    expect([countWords(41), countWords(0), countWords(null)]).toEqual(['41', '0', null])
  })
})

describe('what a blank is called in the table of the agents', () => {
  it('says "does not apply" for the hand-overs of the lead and of the judge, whom nobody hands work', () => {
    expect([handedWords(CHIEF), handedWords(JUDGE)]).toEqual(['does not apply', 'does not apply'])
  })

  it('says the count of a helper, 0 included, and leaves a count the server did not give a helper as null: not recorded', () => {
    expect([handedWords(SYSTEMS), handedWords(RISK), handedWords({ ...SYSTEMS, handed: null })]).toEqual(['3', '0', null])
  })

  it('says a number the server gave for the lead as the number: it says "does not apply" only for a blank', () => {
    expect(handedWords({ ...CHIEF, handed: 2 })).toBe('2')
  })

  it('says "no call" for an agent that made none, and nothing of its own (not recorded) when the guard\'s log could not be read', () => {
    expect([noCallWords(RISK), noCallWords({ ...RISK, calls: null })]).toEqual(['no call', null])
  })
})
