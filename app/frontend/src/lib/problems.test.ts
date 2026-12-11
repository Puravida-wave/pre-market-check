import { describe, expect, it } from 'vitest'
import { couldNotRead, NO_REASON, partWords, reasonsFor, sentencesFor, unplaced } from './problems'

const problems = [
  { part: 'drafts', sentence: 'feedback/drafts.json is not valid JSON.' },
  { part: 'learning', sentence: 'feedback/proposals could not be listed.' },
]

describe('what the server says it could not read', () => {
  it('gives the sentences of one part', () => {
    expect(sentencesFor('drafts', problems)).toEqual(['feedback/drafts.json is not valid JSON.'])
    expect(sentencesFor('notes', problems)).toEqual([])
  })

  it('knows that a part could not be read only when the server said so', () => {
    expect(couldNotRead('drafts', problems)).toBe(true)
    expect(couldNotRead('notes', problems)).toBe(false)
  })

  it('gives a sentence for every part that is null, even when the server gave none', () => {
    expect(reasonsFor('notes', problems)).toEqual([NO_REASON])
    expect(reasonsFor('learning', problems)).toEqual(['feedback/proposals could not be listed.'])
  })

  it('names a part in words, not by the key of the answer', () => {
    expect(partWords('hold_or_trade')).toBe('hold or trade')
  })

  it('keeps the problems about parts the screen shows nowhere', () => {
    expect(unplaced(problems, ['drafts'])).toEqual([problems[1]])
  })
})
