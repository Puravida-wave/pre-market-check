// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, READS_THE_SOURCE } from '@shared/rules/prove'
import { parse } from '@shared/rules/syntax'
import { readTree } from '@shared/rules/tree'
import { NO_CONSOLE } from './safety.rules'
import { FILE_SIZE, FUNCTION_SIZE, NO_WIDE_LINE } from './structure.rules'
import { TEST_RULES } from './tests.rules'
import { TYPE_RULES } from './types.rules'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

// The checks of the shared parts (src/shared/rules) are code like any other: they keep the shape they ask of the screens.
describe('the checks of the shared parts keep the shape the screens keep', { timeout: READS_THE_SOURCE }, () => {
  const files = readTree(['.ts', '.tsx'], 'shared/rules').map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of [FILE_SIZE, FUNCTION_SIZE, NO_WIDE_LINE, ...TYPE_RULES, NO_CONSOLE, ...TEST_RULES]) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
