import { describe, expect, it } from 'vitest'
import { colourOf, over, ratio, tokenColour } from './contrast'

describe('the contrast of two colours, as WCAG 2 counts it', () => {
  it('is 21 for white on black and 1 for a colour on itself', () => {
    expect(ratio(colourOf('#ffffff'), colourOf('#000000'))).toBeCloseTo(21, 5)
    expect(ratio(colourOf('#336699'), colourOf('#336699'))).toBeCloseTo(1, 5)
  })

  it('is 4.54 for the grey #767676 on white, the lightest grey of 4.5 on white', () => {
    expect(ratio(colourOf('#767676'), colourOf('#ffffff'))).toBeCloseTo(4.54, 2)
  })

  it('lays a see-through colour over its ground before it counts it', () => {
    const shown = over(colourOf('rgba(255, 255, 255, 0.5)'), colourOf('#000000'))
    expect([shown.red, shown.green, shown.blue]).toEqual([128, 128, 128])
  })

  it('reads a token of the desk, and says so when there is none', () => {
    expect(tokenColour('var(--bar-fg)')).toEqual({ red: 255, green: 255, blue: 255, alpha: 1 })
    expect(() => tokenColour('var(--no-such-token)')).toThrow('not a token of the desk')
  })
})
