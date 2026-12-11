import tokens from '@shared/design/tokens.css?raw'
import { describe, expect, it } from 'vitest'
import desk from '../../styles/tokens.css?raw'
import { declarationsOf } from '../../test/css'
import layout from './layout.css?raw'

/** What the sheets say for the desk: the shared `:root`, then the App's `:root[data-app="desk"]` over it, which is what `<html data-app="desk">` selects. */
function deskTokens(): Map<string, string> {
  const all = new Map<string, string>()
  for (const [css, selector] of [[tokens, ':root'], [desk, ':root[data-app="desk"]']] as const) {
    for (const [property, value] of declarationsOf(css, selector) ?? []) if (property.startsWith('--')) all.set(property, value)
  }
  return all
}

describe('the bar', () => {
  const top = declarationsOf(layout, '.dx-top')
  const bar = declarationsOf(layout, '.dx-bar')

  it('stays at the top of the page while it scrolls, with the strip and the line of the last tool under its dark part', () => {
    expect(top?.get('position')).toBe('sticky')
    expect(top?.get('top')).toBe('0')
  })

  it('is at least 60px high', () => {
    expect(bar?.get('min-height')).toBe('60px')
  })

  it('is painted with the bar colour, and that colour is a solid dark', () => {
    expect(bar?.get('background-color')).toBe('var(--bar-bg)')
    const colour = deskTokens().get('--bar-bg') ?? ''
    expect(colour).toMatch(/^#[0-9a-f]{6}$/i)
    const [red, green, blue] = [1, 3, 5].map((at) => parseInt(colour.slice(at, at + 2), 16))
    expect(Math.max(red ?? 255, green ?? 255, blue ?? 255)).toBeLessThanOrEqual(0x33)
  })

  it('keeps the colour solid in the sandbox too: the tint is laid over it, not put in its place', () => {
    const sandbox = declarationsOf(layout, '.dx-bar[data-mode="sandbox"]')
    expect([...(sandbox?.keys() ?? [])]).toEqual(['background-image'])
  })

  it('keeps the colour solid when the data is old: the tint is laid over it, not put in its place', () => {
    const old = declarationsOf(layout, '.dx-top[data-old] .dx-bar')
    expect([...(old?.keys() ?? [])]).toEqual(['background-image'])
  })
})
