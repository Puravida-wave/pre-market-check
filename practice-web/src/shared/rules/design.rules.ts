import { offendersOf, type Declaration } from './css'
import type { SourceFile } from './file'
import type { Rule } from './offence'

const COLOUR_LITERAL = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(/
const PIXELS = /\d(?:\.\d+)?px\b/

const withoutUrls = (value: string): string => value.replace(/url\([^)]*\)/g, '')

/** A font size is written in `font-size`, or as the size part of the `font` shorthand. */
function isFontSize(declaration: Declaration): boolean {
  return declaration.property === 'font-size' || declaration.property === 'font'
}

export const NO_COLOUR_LITERAL: Rule<SourceFile> = {
  sentence: 'A colour is a token of the design system: no hex colour, rgb(), hsl() or other colour function.',
  find: (file) => offendersOf(file, (declaration) => COLOUR_LITERAL.test(withoutUrls(declaration.value))),
}

export const NO_FONT_FAMILY: Rule<SourceFile> = {
  sentence: 'A font is a token of the design system: no font-family declaration.',
  find: (file) => offendersOf(file, (declaration) => declaration.property === 'font-family'),
}

export const NO_PIXEL_FONT_SIZE: Rule<SourceFile> = {
  sentence: 'A font size is a token of the design system: no size in pixels.',
  find: (file) => offendersOf(file, (declaration) => isFontSize(declaration) && PIXELS.test(declaration.value)),
}

/** The rules for a style sheet outside the design system: it says nothing of its own, only what the tokens say. */
export const OWN_LOOK_RULES = [NO_COLOUR_LITERAL, NO_FONT_FAMILY, NO_PIXEL_FONT_SIZE]

/** A custom property is defined in one file, the tokens file of the design system. Every other style sheet may only use them. */
export function definedInTokensOnly(tokensFile: string): Rule<SourceFile> {
  return {
    sentence: 'A custom property is defined in the tokens file only: use a token, or add one to the tokens file.',
    find: (file) => file.path === tokensFile ? [] : offendersOf(file, (declaration) => declaration.property.startsWith('--')),
  }
}
