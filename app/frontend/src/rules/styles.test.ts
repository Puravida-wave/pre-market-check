// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { offences, type Rule } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { readSources, type SourceFile } from './source'
import {
  appTokens, NO_BORDER_LINES, NO_FIXED_MIN_WIDTH, NO_SHADOW_RING, NOTHING_MOVES_BY_ITSELF, OUTLINE_IS_THE_FOCUS_RING, STYLE_RULES, TOKENS_SHEET, tokensOnly,
} from './styles.rules'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const TOKENS_ONLY = tokensOnly(['--ink', '--focus'])
const sheet = (text: string): SourceFile => ({ path: 'styles/sample.css', text })

const PROOFS: Proof<SourceFile>[] = [
  { rule: TOKENS_ONLY, kept: '.a { color: var(--ink); background: var(--focus) }', broken: '.a { color: var(--ink) }\n.b { color: var(--inkk) }', line: 2 },
  { rule: TOKENS_ONLY, kept: '.a { color: var(--ink) }', broken: ':root { --dx-gap: 4px }\n.a { gap: var(--dx-gap) }', line: 2 },
  {
    rule: NO_BORDER_LINES,
    kept: '.a { border: none; border-radius: 4px; border-top: 0 }',
    broken: '.a { border-radius: 4px }\n.b { border: 1px solid var(--ink) }',
    line: 2,
  },
  {
    rule: OUTLINE_IS_THE_FOCUS_RING,
    kept: 'a:focus-visible { outline: 2px solid var(--focus) }\n.b { outline: none }',
    broken: '.a { outline: 2px solid var(--focus) }',
    line: 1,
  },
  {
    rule: OUTLINE_IS_THE_FOCUS_RING,
    kept: 'a:focus-visible { outline: 2px solid var(--focus) }',
    broken: 'a:focus-visible { outline: 1px dotted var(--focus) }',
    line: 1,
  },
  { rule: NO_SHADOW_RING, kept: '.a { box-shadow: 0 2px 6px var(--ink) }', broken: '.a { box-shadow: 0 0 0 2px var(--focus) }', line: 1 },
  {
    rule: NOTHING_MOVES_BY_ITSELF,
    kept: '.a { animation: none; transition: color 0.2s }',
    broken: '.a { gap: 1px }\n.b { animation: pulse 1s infinite }',
    line: 2,
  },
  { rule: NO_FIXED_MIN_WIDTH, kept: '.a { min-width: 0; min-width: 64px }', broken: '.a { gap: 1px }\n.b { min-width: 480px }', line: 2 },
]

describe('the style sheets use the look of the app', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, sheet)

  it("proof: the tokens of the app are those of the shared tokens.css and of the App's own styles/tokens.css", () => {
    expect(appTokens()).toContain('--focus')
    expect(appTokens()).toContain('--desk-line')
    expect(appTokens().length).toBeGreaterThan(50)
  })

  // The sheet of tokens is where colours and sizes are written: the rules of the look read every other sheet.
  const sheets = readSources(['.css']).filter((sheet) => sheet.path !== TOKENS_SHEET)
  it('reads the style sheets it holds', () => expectFound('.css file', sheets.length))
  it('leaves out the sheet of tokens, and only that one', () => {
    expect(readSources(['.css']).length - sheets.length).toBe(1)
  })
  const rules: Rule<SourceFile>[] = [...STYLE_RULES, tokensOnly(appTokens())]
  for (const rule of rules) {
    it(rule.sentence, () => expectNone(offences(rule, sheets, EXCEPTIONS)))
  }
})
