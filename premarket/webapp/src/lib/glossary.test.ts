import { describe, expect, it } from 'vitest'
import { entriesIn, entryFor, GLOSSARY, pieces } from './glossary'

const entryNamed = (id: string) => GLOSSARY.find((e) => e.id === id)

describe('the glossary', () => {
  it('has the eight words, each with its own id and a meaning in plain words', () => {
    expect(GLOSSARY.map((e) => e.term)).toEqual(['Missing evidence', 'Discrepancy', 'Known explanation', 'Not yet due', 'Hook', 'Helper', 'Number check', 'Answer key'])
    expect(new Set(GLOSSARY.map((e) => e.id)).size).toBe(GLOSSARY.length)
    for (const e of GLOSSARY) {
      expect(e.meaning.length, e.id).toBeGreaterThan(30)
      expect(e.meaning, e.id).not.toMatch(/[–—]/)
    }
  })

  it('knows the status words that chips show, whatever their case, and nothing else', () => {
    expect(entryFor('Missing evidence')?.id).toBe('missing-evidence')
    expect(entryFor('DISCREPANCY')?.id).toBe('discrepancy')
    expect(entryFor('Known explanation')?.id).toBe('known-explanation')
    expect(entryFor('Not yet due')?.id).toBe('not-yet-due')
    expect(entryFor('Completed')).toBeUndefined()
    expect(entryFor('Discrepancy and more')).toBeUndefined()
  })

  it('cuts a sentence at its terms, and marks each term only the first time', () => {
    expect(pieces('The discrepancy is a discrepancy until the Number Check runs.')).toEqual([
      'The ', { entry: entryNamed('discrepancy'), text: 'discrepancy' }, ' is a discrepancy until the ', { entry: entryNamed('number-check'), text: 'Number Check' }, ' runs.',
    ])
  })

  it('knows plural forms, and does not cut inside another word', () => {
    expect(pieces('Four helpers, and two discrepancies.')).toEqual(['Four ', { entry: entryNamed('helper'), text: 'helpers' }, ', and two ', { entry: entryNamed('discrepancy'), text: 'discrepancies' }, '.'])
    expect(pieces('A shook and a helpful word.')).toEqual(['A shook and a helpful word.'])
  })

  it('gives a text with no term back whole', () => {
    expect(pieces('Nothing here.')).toEqual(['Nothing here.'])
    expect(pieces('')).toEqual([''])
  })
})

describe('the words a page uses', () => {
  it('lists each word of the glossary once, in the order the text first uses it', () => {
    const text = 'The number check opens each file. A discrepancy is raised once, and the number check says so again. Ask the helpers.'
    expect(entriesIn(text).map((e) => e.id)).toEqual(['number-check', 'discrepancy', 'helper'])
  })

  it('lists nothing for a text with no word of the glossary', () => {
    expect(entriesIn('Press Run.')).toEqual([])
    expect(entriesIn('')).toEqual([])
  })
})
