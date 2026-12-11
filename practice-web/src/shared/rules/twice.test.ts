// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { place, type Placed } from './layout'
import { offences } from './offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from './prove'
import { parseMany } from './samples'
import type { Parsed } from './syntax'
import { isProductCode, readParsed } from './tree'
import { BODY_EXISTS_ONCE, NAME_IS_IN_ONE_ROOT, declaredWhere } from './twice.rules'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const read = (sample: string): Placed<Parsed>[] => parseMany(sample).map((file) => place(file))

const SUM = (name: string, items: string, sum: string, item: string, step = `${sum} += ${item}`): string => [
  `function ${name}(${items}: number[]): number {`,
  `  let ${sum} = 0`,
  `  for (const ${item} of ${items}) {`,
  `    ${step}`,
  '  }',
  `  return ${sum}`,
  '}',
].join('\n')

/** The same function as SUM, with comments and blank lines and other names: a copy that only looks different. */
const COMMENTED_SUM = [
  '// the same, with a note', '', 'function add(values: number[]): number {', '  // start at zero', '  let acc = 0', '',
  '  for (const value of values) {', '    acc += value', '  }', '  return acc', '}',
].join('\n')

const NAMES: Proof<Placed<Parsed>[]>[] = [
  {
    rule: NAME_IS_IN_ONE_ROOT,
    kept: '//// shared/lib/a.ts\nexport function clock() { return 1 }\n//// practice/lib/b.ts\nexport function words() { return 2 }',
    broken: '//// shared/lib/a.ts\nexport function clock() { return 1 }\n//// practice/lib/b.ts\nconst x = 1\nexport function clock() { return 2 }',
    line: 2,
  },
  {
    rule: NAME_IS_IN_ONE_ROOT,
    kept: '//// practice/lib/a.ts\nexport function clock() { return 1 }\n//// practice/screens/b.ts\nexport function clock() { return 2 }',
    broken: '//// shared/lib/a.ts\nexport const Panel = () => <p />\n//// practice/ui/b.tsx\nexport default function Panel() { return <b /> }',
    line: 1,
  },
  {
    rule: NAME_IS_IN_ONE_ROOT,
    kept: '//// shared/a.ts\nfunction clock() { return 1 }\n//// practice/b.ts\nexport function clock() { return 2 }',
    broken: '//// shared/a.ts\nexport function useRead() { return 1 }\n//// practice/b.ts\nconst x = 1\nconst useRead = () => 2\nexport { useRead }',
    line: 2,
  },
]

const BODIES: Proof<Placed<Parsed>[]>[] = [
  {
    rule: BODY_EXISTS_ONCE,
    kept: `//// shared/a.ts\nexport ${SUM('total', 'items', 'sum', 'item')}\n//// practice/b.ts\n${SUM('add', 'values', 'acc', 'value', 'acc -= value')}`,
    broken: `//// shared/a.ts\nexport ${SUM('total', 'items', 'sum', 'item')}\n//// practice/b.ts\nconst one = 1\n${SUM('add', 'values', 'acc', 'value')}`,
    line: 2,
  },
  {
    rule: BODY_EXISTS_ONCE,
    kept: '//// shared/a.ts\nfunction a(x: number): number {\n  return x + 1\n}\n//// practice/b.ts\nfunction b(y: number): number {\n  return y + 1\n}',
    broken: `//// shared/a.ts\n${SUM('total', 'items', 'sum', 'item')}\n//// practice/b.ts\n${COMMENTED_SUM}`,
    line: 3,
  },
  {
    rule: BODY_EXISTS_ONCE,
    kept: `//// practice/a.ts\n${SUM('total', 'items', 'sum', 'item')}\n//// practice/b.ts\n${SUM('add', 'values', 'acc', 'value', 'acc = value')}`,
    broken: `//// practice/a.ts\n${SUM('total', 'items', 'sum', 'item')}\nconst unrelated = 1\n${SUM('again', 'rows', 'n', 'row')}`,
    line: 9,
  },
]

describe('nothing exists twice', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(NAMES, read)
  proveBothWays(BODIES, read)

  it('proof: the files of the App, which its own rules place, are compared with the shared ones, and the shared one is the one that is kept', () => {
    const [shared, app] = parseMany(`//// lib/a.ts\nexport ${SUM('total', 'items', 'sum', 'item')}\n//// lib/b.ts\n${COMMENTED_SUM}\nexport const clock = 1`)
    if (shared === undefined || app === undefined) throw new Error('The sample holds two files.')
    const found = BODY_EXISTS_ONCE.find([place(app, 'app'), place(shared, 'shared')])
    expect(found.map((offender) => `${offender.path}:${offender.line}  ${offender.found}`)).toEqual(['lib/b.ts:3  add has the body of total at lib/a.ts:1'])
  })

  it('proof: a name the App exports that shared exports too is found in the App, and a name that only the App exports is not', () => {
    const [shared, app] = parseMany([
      '//// lib/a.ts', 'export function clock() { return 1 }', '//// lib/b.ts', 'export function clock() { return 2 }', 'export function words() { return 3 }',
    ].join('\n'))
    if (shared === undefined || app === undefined) throw new Error('The sample holds two files.')
    const found = NAME_IS_IN_ONE_ROOT.find([place(app, 'app'), place(shared, 'shared')])
    expect(found.map((offender) => `${offender.path}:${offender.line}  ${offender.found}`)).toEqual(['lib/b.ts:1  clock is also exported at lib/a.ts:1'])
  })

  describe('under the layout of the guide', () => {
    const files = readParsed().filter((file) => isProductCode(file.path))
    it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
    const compared = declaredWhere(files).filter((declared) => declared.print !== '')
    it('compares the functions of six lines or more that it holds', () => expectFound('function of six lines or more', compared.length))
    it(NAME_IS_IN_ONE_ROOT.sentence, () => expectNone(offences(NAME_IS_IN_ONE_ROOT, [files], EXCEPTIONS)))
    it(BODY_EXISTS_ONCE.sentence, () => expectNone(offences(BODY_EXISTS_ONCE, [files], EXCEPTIONS)))
  })
})
