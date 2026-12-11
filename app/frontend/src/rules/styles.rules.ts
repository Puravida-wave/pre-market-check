import { customProperties, offendersOf, sharedTokens, type Declaration } from '@shared/rules/css'
import { OWN_LOOK_RULES } from '@shared/rules/design.rules'
import type { Rule } from '@shared/rules/offence'
import { readFrontendFile, type SourceFile } from './source'

// The same reading of a border, an outline and a shadow as src/shared/design/noBorders.test.ts, which does not export its reader.
const BORDER = /^(?:-\w+-)?border(?!-radius$|-box$|-spacing$|-collapse$)/
const OFF = /^(?:none|0|0 none|transparent)$/
const FOCUS_RING = /^2px solid var\(--focus\)$/
const SHADOW_RING = /(^|,\s*)0 0 0 [12]px/
const FIXED_MIN_WIDTH = /^\d{3,}px$/

/** The App's own sheet of tokens, by its path from `src`: the desk's theme, which lies over the shared one. Values are written here, in no other sheet. */
export const TOKENS_SHEET = 'styles/tokens.css'

/** The tokens of the App: those of the shared design, and those its own sheet adds to them. */
export function appTokens(): string[] {
  return [...sharedTokens(), ...customProperties(readFrontendFile(`src/${TOKENS_SHEET}`))]
}

/** Every `var(--name)` names a token of the app: this folder defines no property of its own. */
export function tokensOnly(known: readonly string[]): Rule<SourceFile> {
  const used = (d: Declaration): string[] => [...d.value.matchAll(/var\((--[\w-]+)/g)].map((match) => match[1] ?? '')
  return {
    sentence: "Use the app's tokens only: every var(--name) names a token of the shared tokens.css or of the App's own styles/tokens.css.",
    find: (file) => offendersOf(file, (d) => used(d).some((name) => !known.includes(name))),
  }
}

export const NO_BORDER_LINES: Rule<SourceFile> = {
  sentence: 'No border lines: every border is none, 0 or transparent (the look of the app is shade and space).',
  find: (file) => offendersOf(file, (d) => BORDER.test(d.property) && !OFF.test(d.value)),
}

export const OUTLINE_IS_THE_FOCUS_RING: Rule<SourceFile> = {
  sentence: 'The only outline is the keyboard focus ring: 2px solid var(--focus), on :focus-visible.',
  find: (file) => offendersOf(file, (d) => {
    if (d.property !== 'outline' || OFF.test(d.value)) return false
    return !FOCUS_RING.test(d.value) || !/:focus-visible|:has\(:focus-visible\)/.test(d.selector)
  }),
}

export const NO_SHADOW_RING: Rule<SourceFile> = {
  sentence: 'No outline drawn with a shadow: no 0 0 0 shadow of one or two pixels.',
  find: (file) => offendersOf(file, (d) => d.property === 'box-shadow' && SHADOW_RING.test(d.value)),
}

export const NO_FIXED_MIN_WIDTH: Rule<SourceFile> = {
  sentence: 'No fixed minimum width of 100 pixels or more: the page must fit a narrow window.',
  find: (file) => offendersOf(file, (d) => d.property === 'min-width' && FIXED_MIN_WIDTH.test(d.value)),
}

export const NOTHING_MOVES_BY_ITSELF: Rule<SourceFile> = {
  sentence: 'Nothing blinks or moves by itself: no animation.',
  find: (file) => offendersOf(file, (d) => /^animation/.test(d.property) && d.value !== 'none'),
}

export const STYLE_RULES = [...OWN_LOOK_RULES, NO_BORDER_LINES, OUTLINE_IS_THE_FOCUS_RING, NO_SHADOW_RING, NO_FIXED_MIN_WIDTH, NOTHING_MOVES_BY_ITSELF]
