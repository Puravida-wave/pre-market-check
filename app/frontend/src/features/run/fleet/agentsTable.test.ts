import { describe, expect, it } from 'vitest'
import { declarationsIn, declarationsOf } from '../../../test/css'
import agents from './fleet.css?raw'
import cards from '../FleetCards.tsx?raw'

const table = (selector: string) => declarationsOf(agents, selector)

describe('the team table', () => {
  it('keeps each word of a heading whole, so that "Where it stands" is never broken letter by letter', () => {
    expect(table('.dx-agents-table .dx-table thead th')?.get('white-space')).toBe('nowrap')
  })

  it('scrolls sideways in a narrow window, inside its card, instead of cutting a word', () => {
    expect(table('.dx-agents-table')?.get('overflow-x')).toBe('auto')
  })

  it('breaks a line only between words: no rule of this sheet lets a word break by letter', () => {
    const letterBreaks = declarationsIn(agents).filter((one) => (
      (one.property === 'overflow-wrap' && one.value !== 'normal') || (one.property === 'word-break' && one.value !== 'normal') || one.property === 'hyphens'
    ))
    expect(letterBreaks).toEqual([])
  })

  it('never breaks a model, a state or a count: the cell\'s words stand on one line', () => {
    expect(table('.dx-agents-table .dx-nobreak')?.get('white-space')).toBe('nowrap')
  })
})

describe('the fleet\'s style sheet', () => {
  it('is taken in by the cards that draw the fleet: a jsdom page is the same without it, and a real page is drawn bare', () => {
    expect(cards).toContain("import './fleet/fleet.css'")
  })

  it('styles the part inside the team\'s card that says what the agents are doing now', () => {
    expect(declarationsOf(agents, '.dx-fleet-sub h3')?.get('margin')).toBe('0')
  })
})
