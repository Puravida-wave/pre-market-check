// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { terminalTheme, THEME_TOKENS } from './look'

const tokensCss = readFileSync(new URL('../../../shared/design/tokens.css', import.meta.url), 'utf8')
/** The text of one theme block: the light one is `:root {`, the dark one is `:root[data-theme="dark"] {`. */
const block = (opener: string) => {
  const start = tokensCss.indexOf(opener)
  return tokensCss.slice(start, tokensCss.indexOf('\n}', start))
}

describe('the terminal colours', () => {
  it('reads every colour of the xterm theme from a token, and leaves out one that is not set', () => {
    const read = (token: string) => (token === '--term-red' ? '  ' : `value of ${token}`)
    const theme = terminalTheme(read)
    expect(theme.background).toBe('value of --term-bg')
    expect(theme.foreground).toBe('value of --term-fg')
    expect(theme.cursor).toBe('value of --term-cursor')
    expect(theme.cursorAccent).toBe('value of --term-cursor-ink')
    expect(theme.selectionBackground).toBe('value of --term-selection')
    expect(theme.brightWhite).toBe('value of --term-bright-white')
    expect('red' in theme).toBe(false)
    expect(Object.keys(theme)).toHaveLength(Object.keys(THEME_TOKENS).length - 1)
  })

  it('covers the sixteen ANSI colours, the cursor, the selection and the two basics', () => {
    expect(Object.keys(THEME_TOKENS)).toHaveLength(21)
  })

  it('has a value for every one of those tokens, set once for both themes', () => {
    const css = block(':root {')
    for (const token of Object.values(THEME_TOKENS)) expect(css, token).toMatch(new RegExp(`${token}:\\s*[^;]+;`))
  })

  it('is a dark panel in both themes: dark ground, light text, jade selection', () => {
    const light = block(':root {')
    expect(light).toContain('--term-bg: #1d2321;')
    expect(light).toContain('--term-fg: #dde2df;')
    expect(light).toContain('--term-selection: rgba(90, 158, 143, 0.30);')
    expect(light).toContain('--term-red: #f0867c;')
    expect(block(':root[data-theme="dark"] {')).toContain('--term-bg: #161918;')
  })
})
