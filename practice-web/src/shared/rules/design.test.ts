// @vitest-environment node
import { describe, expect, it } from 'vitest'
import type { SourceFile } from './file'
import { NO_COLOUR_LITERAL, NO_FONT_FAMILY, NO_PIXEL_FONT_SIZE, OWN_LOOK_RULES, definedInTokensOnly } from './design.rules'
import { DESIGN_FOLDER, TOKENS_FILE, inFolder, place } from './layout'
import { offences } from './offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from './prove'
import { readTree } from './tree'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const DEFINED_IN_TOKENS_ONLY = definedInTokensOnly(TOKENS_FILE)
const sheet = (text: string): SourceFile => ({ path: 'practice/styles/sample.css', text })

const PROOFS: Proof<SourceFile>[] = [
  { rule: NO_COLOUR_LITERAL, kept: '.a { color: var(--ink); background: url(#c1d) }', broken: '.a { color: var(--ink) }\n.b { color: #1a2b3c }', line: 2 },
  { rule: NO_COLOUR_LITERAL, kept: '/* #fff in a comment */\n.a { gap: 4px }', broken: '/* a\ncomment */\n.a { color: rgba(0, 0, 0, 0.5) }', line: 3 },
  { rule: NO_COLOUR_LITERAL, kept: '.a { color: var(--ink) }', broken: '@media (max-width: 900px) {\n  .a { color: hsl(10, 20%, 30%) }\n}', line: 2 },
  {
    rule: NO_FONT_FAMILY,
    kept: '.a { font: var(--weight-medium) var(--text-s) var(--font-sans) }',
    broken: '.a { color: var(--ink); font-family: Georgia }',
    line: 1,
  },
  { rule: NO_PIXEL_FONT_SIZE, kept: '.a { font-size: var(--text-s); gap: 12px }', broken: '.a { gap: 4px }\n.b { font-size: 13px }', line: 2 },
  {
    rule: NO_PIXEL_FONT_SIZE,
    kept: '.a { font: var(--weight-medium) var(--text-s) var(--font-sans) }',
    broken: '.a { font: 500 12px/16px var(--font-sans) }',
    line: 1,
  },
  { rule: DEFINED_IN_TOKENS_ONLY, kept: '.a { color: var(--ink); gap: var(--gap) }', broken: '.a { color: var(--ink) }\n:root { --dx-gap: 4px }', line: 2 },
]

describe('every part is built from one design system', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, sheet)

  it('proof: the tokens file itself defines the custom properties', () => {
    expect(DEFINED_IN_TOKENS_ONLY.find({ path: TOKENS_FILE, text: ':root { --ink: #111; --gap: 4px }' })).toEqual([])
  })

  describe('under the layout of the guide', () => {
    const sheets = readTree(['.css']).map((file) => place(file))
    const apps = sheets.filter((file) => file.root !== undefined && !inFolder(file.path, DESIGN_FOLDER))
    it('reads the style sheets it holds', () => expectFound('.css file', sheets.length))
    it('holds the tokens file in the design folder', () => expect(sheets.map((file) => file.path)).toContain(TOKENS_FILE))
    for (const rule of OWN_LOOK_RULES) {
      it(rule.sentence, () => expectNone(offences(rule, apps, EXCEPTIONS)))
    }
    it(DEFINED_IN_TOKENS_ONLY.sentence, () => expectNone(offences(DEFINED_IN_TOKENS_ONLY, apps, EXCEPTIONS)))
  })
})
