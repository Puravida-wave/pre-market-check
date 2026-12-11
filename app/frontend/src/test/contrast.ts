import tokens from '@shared/design/tokens.css?raw'
import desk from '../styles/tokens.css?raw'
import { declarationsOf } from './css'

/** A colour as its red, green and blue (0 to 255) and how much of it shows (0 to 1). */
export interface Colour {
  red: number
  green: number
  blue: number
  alpha: number
}

/** WCAG 2.x AA for text of the size the Terminal sets (under 18 pt): the lowest ratio of light to dark that is readable. */
export const AA = 4.5

/** What the sheets say for the desk: the shared `:root`, then the App's `:root[data-app="desk"]` over it, which is what `<html data-app="desk">` selects. */
export function deskTokens(): Map<string, string> {
  const all = new Map<string, string>()
  for (const [css, selector] of [[tokens, ':root'], [desk, ':root[data-app="desk"]']] as const) {
    for (const [property, value] of declarationsOf(css, selector) ?? []) if (property.startsWith('--')) all.set(property, value)
  }
  return all
}

/** A colour written `#rrggbb` or `rgba(r, g, b, a)`, as the tokens write them. */
export function colourOf(written: string): Colour {
  const hex = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(written)
  if (hex !== null) return { red: parseInt(hex[1] ?? '0', 16), green: parseInt(hex[2] ?? '0', 16), blue: parseInt(hex[3] ?? '0', 16), alpha: 1 }
  const rgba = /^rgba?\(\s*(\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\s*\)$/.exec(written)
  if (rgba === null) throw new Error(`The colour ${written} is not one the tokens write: #rrggbb or rgba(r, g, b, a).`)
  return { red: Number(rgba[1]), green: Number(rgba[2]), blue: Number(rgba[3]), alpha: rgba[4] === undefined ? 1 : Number(rgba[4]) }
}

/** The colour that shows when `top` is laid over a solid `ground`. */
export function over(top: Colour, ground: Colour): Colour {
  const mix = (a: number, b: number) => Math.round(a * top.alpha + b * (1 - top.alpha))
  return { red: mix(top.red, ground.red), green: mix(top.green, ground.green), blue: mix(top.blue, ground.blue), alpha: 1 }
}

const channel = (value: number): number => {
  const unit = value / 255
  return unit <= 0.03928 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4
}

const luminance = (colour: Colour): number => 0.2126 * channel(colour.red) + 0.7152 * channel(colour.green) + 0.0722 * channel(colour.blue)

/** The WCAG contrast ratio of two solid colours, from 1 to 21. */
export function ratio(a: Colour, b: Colour): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return ((light ?? 0) + 0.05) / ((dark ?? 0) + 0.05)
}

/** The value of a token of the desk, by its `var(--name)`; throws when the token is not there, so a test never reads a colour it guessed. */
export function tokenColour(use: string): Colour {
  const name = /^var\((--[\w-]+)\)$/.exec(use)?.[1]
  const value = name === undefined ? undefined : deskTokens().get(name)
  if (value === undefined) throw new Error(`${use} is not a token of the desk.`)
  return colourOf(value)
}
