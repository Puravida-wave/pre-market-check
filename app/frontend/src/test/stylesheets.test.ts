import tokens from '@shared/design/tokens.css?raw'
import { describe, expect, it } from 'vitest'
import desk from '../styles/tokens.css?raw'
import { declarationsIn, declarationsOf, tokensUsed } from './css'

/** Every stylesheet of the App that uses tokens, as text, by its path: a screen's is found here as soon as it is written. The sheet of tokens defines them. */
const SHEETS = Object.entries(import.meta.glob<string>(['../**/*.css', '!../styles/tokens.css'], { query: '?raw', import: 'default', eager: true }))

/** What the sheets say for the desk: the shared `:root`, then the App's `:root[data-app="desk"]` over it, which is what `<html data-app="desk">` selects. */
function deskTokens(): Set<string> {
  const names = new Set<string>()
  for (const [css, selector] of [[tokens, ':root'], [desk, ':root[data-app="desk"]']] as const) {
    for (const property of declarationsOf(css, selector)?.keys() ?? []) if (property.startsWith('--')) names.add(property)
  }
  return names
}

/** The one token that is not in the sheets: the page measures its bar and sets it. */
const SET_BY_THE_PAGE = '--bar-height'

describe('the stylesheets of the App', () => {
  it('are found: a test that reads no sheet proves nothing', () => {
    expect(SHEETS.length).toBeGreaterThan(3)
    expect(SHEETS.every(([, css]) => css.length > 0)).toBe(true)
  })

  describe.each(SHEETS)('%s', (_path, css) => {
    it('uses only tokens that the desk defines', () => {
      const defined = deskTokens()
      expect([...tokensUsed(css)].filter((token) => !defined.has(token) && token !== SET_BY_THE_PAGE)).toEqual([])
    })

    it('names no colour of its own: every colour is a token', () => {
      expect(css.replace(/\/\*[\s\S]*?\*\//g, '')).not.toMatch(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/i)
    })

    it('draws no border and no outline: a rule that says either says none', () => {
      const BORDER = /^(border|outline)(-(top|right|bottom|left|width|style|color))?$/
      const drawn = declarationsIn(css).filter(({ property, value }) => BORDER.test(property) && value !== 'none' && value !== '0')
      expect(drawn).toEqual([])
    })
  })
})
