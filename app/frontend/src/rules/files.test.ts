// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { A_JSON_FILE_IS_JSON, EVERY_FILE_IS_READ, FILE_RULES } from './files.rules'
import { readEverySource, type SourceFile } from './source'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const file = (sample: string): SourceFile => {
  const [path = '', text = ''] = sample.split('\n----\n')
  return { path, text }
}

const PROOFS: Proof<SourceFile>[] = [
  { rule: EVERY_FILE_IS_READ, kept: 'lib/a.ts\n----\nexport const a = 1', broken: 'lib/a.mts\n----\nexport const a = 1', line: 1 },
  { rule: EVERY_FILE_IS_READ, kept: 'styles/a.css\n----\n.a { color: var(--ink) }', broken: 'lib/a.js\n----\nexport const a = eval(text)', line: 1 },
  { rule: EVERY_FILE_IS_READ, kept: 'test/a.json\n----\n{}', broken: 'start/a.mjs\n----\nexport const a = 1', line: 1 },
  {
    rule: EVERY_FILE_IS_READ,
    kept: 'features/a/A.tsx\n----\nexport const A = () => <p />',
    broken: 'features/a/A.jsx\n----\nexport const A = () => <p />',
    line: 1,
  },
  { rule: A_JSON_FILE_IS_JSON, kept: 'test/a.json\n----\n{ "a": [1, 2] }', broken: 'test/a.json\n----\n{ "a": [1, 2 }', line: 1 },
  { rule: A_JSON_FILE_IS_JSON, kept: 'lib/a.ts\n----\n{ not json }', broken: 'test/b.json\n----\n', line: 1 },
]

describe('every file of the screens is read by a rule', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, file)

  const files = readEverySource()
  it('reads the files it holds, of every ending', () => expectFound('file under src', files.length))
  for (const rule of FILE_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
