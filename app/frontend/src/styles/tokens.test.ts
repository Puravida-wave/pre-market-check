import shared from '@shared/design/tokens.css?raw'
import { describe, expect, it } from 'vitest'
import { declarationsOf } from '../test/css'
import desk from './tokens.css?raw'

const DESK = ':root[data-app="desk"]'

describe("the desk's theme is the App's own sheet", () => {
  const theme = declarationsOf(desk, DESK)

  it('is set for <html data-app="desk">: a light page, white cards, near-black text and a dark bar', () => {
    expect(theme?.get('--page')).toBe('#f5f5f3')
    expect(theme?.get('--panel')).toBe('#ffffff')
    expect(theme?.get('--fg')).toBe('#1a1a1a')
    expect(theme?.get('--bar-bg')).toBe('#1a1a1a')
  })

  it('holds what only the bar uses: the room the page measures under it, the hover and the tints laid over it', () => {
    const bar = ['--bar-height', '--bar-hover', '--bar-tint-sandbox', '--bar-tint-old']
    expect(bar.filter((token) => theme?.has(token) !== true)).toEqual([])
    expect(theme?.get('--bar-height')).toBe('0px')
  })

  it('is the only sheet that names the App: the shared sheet that Practice uses too has no data-app and no token of the bar', () => {
    expect(shared).not.toContain('data-app')
    expect(shared).not.toMatch(/--bar-/)
  })
})
