// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { parseMany, parseOne } from '@shared/rules/samples'
import { parse, type Parsed } from '@shared/rules/syntax'
import { readParsed } from '@shared/rules/tree'
import { BODY_EXISTS_ONCE, NAME_IS_IN_ONE_ROOT } from '@shared/rules/twice.rules'
import { BOUNDARY_RULES, IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY, sharedAndApp } from './boundaries.rules'
import { isTestCode, readSources } from './source'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

// From features/x/A.tsx the repository is five folders up (x, features, src, frontend, app), and Practice is in practice-web/src/practice.
const REPOSITORY = '../../../../..'

const LEAVING: Proof<Parsed>[] = [
  {
    rule: IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY,
    kept: "//// features/x/A.tsx\nimport { a } from '@shared/lib/a'\nimport { b } from '../../lib/b'\nimport { c } from './c'\nimport { r } from 'react'",
    broken: `//// features/x/A.tsx\nimport { a } from '@shared/lib/a'\nimport { b } from '${REPOSITORY}/practice-web/src/shared/lib/b'`,
    line: 2,
  },
  {
    rule: IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY,
    kept: "//// features/x/A.tsx\nimport { a } from '@shared/api/types'",
    broken: `//// features/x/A.tsx\nimport { p } from '${REPOSITORY}/practice-web/src/practice/state/p'`,
    line: 1,
  },
  {
    rule: IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY,
    kept: "//// lib/a.ts\nexport { b } from './b'\nconst load = () => import('../features/x/A')",
    broken: `//// lib/a.ts\nexport { b } from './b'\nconst load = () => import('${REPOSITORY.slice(3)}/practice-web/src/shared/lib/b')`,
    line: 2,
  },
  {
    rule: IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY,
    kept: "//// features/x/A.test.tsx\nimport records from '@contract/real/morning.board.json'",
    broken: "//// features/x/A.test.tsx\nimport { p } from '@shared/../practice/state/p'",
    line: 1,
  },
  {
    rule: IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY,
    kept: "//// rules/a.test.ts\nimport { a } from '../lib/a'",
    broken: "//// rules/a.test.ts\nimport { a } from '../../vite.config'",
    line: 1,
  },
]

const SUM = [
  'export function total(items: number[]): number {',
  '  let sum = 0',
  '  for (const item of items) {',
  '    sum += item',
  '  }',
  '  return sum',
  '}',
].join('\n')
const SAME_BODY = SUM.replace('total', 'add').replaceAll('items', 'values').replaceAll('item', 'value').replaceAll('sum', 'acc')

/** A sample whose first folder says where its files lie: `shared/` is the shared parts, anything else the App. */
function compared(sample: string) {
  const files = parseMany(sample)
  return sharedAndApp(files.filter((file) => file.path.startsWith('shared/')), files.filter((file) => !file.path.startsWith('shared/')))
}

describe('the App imports the shared parts through @shared, and nothing exists twice in the App and the shared parts', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(LEAVING, parseOne)

  it('proof: the rules a single file is judged by are listed, so that the quality hook judges them too', () => {
    expect(BOUNDARY_RULES).toEqual([IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY])
  })

  it('proof: a function of the App with the body of a shared one is a copy of it, and the shared one is the one that is kept', () => {
    const found = BODY_EXISTS_ONCE.find(compared(`//// features/x/sum.ts\n${SAME_BODY}\n//// shared/lib/sum.ts\n${SUM}`))
    const said = found.map((offender) => `${offender.path}:${offender.line}  ${offender.found}`)
    expect(said).toEqual(['features/x/sum.ts:1  add has the body of total at shared/lib/sum.ts:1'])
  })

  it('proof: a function of the App with a different body is not a copy', () => {
    const different = SAME_BODY.replace('acc += value', 'acc -= value')
    expect(BODY_EXISTS_ONCE.find(compared(`//// features/x/sum.ts\n${different}\n//// shared/lib/sum.ts\n${SUM}`))).toEqual([])
  })

  it('proof: a name the App exports that a shared part exports is found in the App, and a name only the App exports is not', () => {
    const sample = [
      '//// shared/lib/a.ts', 'export function clock() { return 1 }',
      '//// features/x/b.ts', 'export function clock() { return 2 }', 'export function words() { return 3 }',
    ].join('\n')
    expect(NAME_IS_IN_ONE_ROOT.find(compared(sample)).map((offender) => `${offender.path}:${offender.line}`)).toEqual(['features/x/b.ts:1'])
  })

  describe('under the layout of the guide', () => {
    const parsed = readSources(['.ts', '.tsx']).map(parse)
    it('reads the source it holds', () => expectFound('.ts or .tsx file', parsed.length))
    for (const rule of BOUNDARY_RULES) {
      it(rule.sentence, () => expectNone(offences(rule, parsed, EXCEPTIONS)))
    }

    const shared = readParsed().filter((file) => file.root === 'shared' && !isTestCode(file.path) && !file.path.endsWith('.sample.tsx'))
    const both = sharedAndApp(shared, parsed.filter((file) => !isTestCode(file.path)))
    it('reads the shared parts and the code of the App that it compares', () => {
      expectFound('shared file', both.filter((file) => file.root === 'shared').length)
      expectFound('file of the App', both.filter((file) => file.root === 'app').length)
    })
    it(NAME_IS_IN_ONE_ROOT.sentence, () => expectNone(offences(NAME_IS_IN_ONE_ROOT, [both], EXCEPTIONS)))
    it(BODY_EXISTS_ONCE.sentence, () => expectNone(offences(BODY_EXISTS_ONCE, [both], EXCEPTIONS)))
  })
})
