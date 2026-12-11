// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { isComponentFile, readSources } from './source'
import { COMPONENT_RULES, FILE_SIZE, FUNCTION_SIZE, NO_INDEX_KEY, NO_STYLE_PROP, NO_WIDE_LINE, ONE_COMPONENT, SIZE_RULES } from './structure.rules'
import { parse, parseSample, type Parsed } from '@shared/rules/syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const lines = (count: number, text: string): string => Array.from({ length: count }, () => text).join('\n')
const func = (inner: number): string => `export function work() {\n${lines(inner, '  step()')}\n}`
const component = (inner: number): string => `export function Page() {\n${lines(inner, '  step()')}\n  return <p>hi</p>\n}`
const test = (inner: number): string => `it('says', () => {\n${lines(inner, '  step()')}\n})`
const table = (call: string, inner: number): string => `${call}('says', (row) => {\n${lines(inner, '  step()')}\n})`

const PROOFS: Proof<Parsed>[] = [
  { rule: FILE_SIZE, kept: lines(150, 'step()'), broken: lines(151, 'step()'), line: 1 },
  { rule: FILE_SIZE, kept: `${lines(300, '// a comment')}\n\n${lines(150, 'step()')}`, broken: lines(151, 'step()'), line: 1 },
  { rule: FUNCTION_SIZE, kept: func(38), broken: func(39), line: 1 },
  { rule: FUNCTION_SIZE, kept: component(77), broken: component(78), line: 1 },
  { rule: FUNCTION_SIZE, kept: test(60 - 2), broken: test(60 - 1), line: 1 },
  { rule: FUNCTION_SIZE, kept: table("describe.each(rows)", 300), broken: table('each(rows)', 300), line: 1 },
  { rule: FUNCTION_SIZE, kept: table('it.each(rows)', 60 - 2), broken: table('it.each(rows)', 60 - 1), line: 1 },
  { rule: FUNCTION_SIZE, kept: table('describe.only', 300), broken: table('items.map', 300), line: 1 },
  { rule: FUNCTION_SIZE, kept: `describe('big', () => {\n${lines(300, '  step()')}\n})`, broken: `function f() {\n${lines(300, '  step()')}\n}`, line: 1 },
  {
    rule: ONE_COMPONENT,
    kept: 'export const A = () => <a />\nexport const limit = 3',
    broken: 'export const A = () => <a />\nexport const B = () => <b />',
    line: 2,
  },
  {
    rule: ONE_COMPONENT,
    kept: 'export const A = () => rows.map((row) => <li key={row} />)',
    broken: 'export const A = () => <a />\nconst B = () => <b />',
    line: 2,
  },
  { rule: ONE_COMPONENT, kept: 'export function A() { return <a /> }', broken: 'export function A() {\n  const B = () => <b />\n  return <B />\n}', line: 2 },
  {
    rule: ONE_COMPONENT,
    kept: 'export const A = memo(function A() { return <a /> })',
    broken: 'const A = memo(() => <a />)\nfunction B() { return <b /> }',
    line: 2,
  },
  { rule: NO_WIDE_LINE, kept: `// ${'x'.repeat(157)}`, broken: `export const ok = 1\n// ${'x'.repeat(158)}`, line: 2 },
  {
    rule: ONE_COMPONENT,
    kept: 'function A() { return <a /> }\nexport { A }',
    broken: 'function A() { return <a /> }\nfunction B() { return <b /> }\nexport { A, B }',
    line: 2,
  },
  {
    rule: NO_INDEX_KEY,
    kept: 'export const A = () => rows.map((row) => <li key={row.id} />)',
    broken: 'export const A = () => rows.map((row, index) => <li key={index} />)',
    line: 1,
  },
  {
    rule: NO_INDEX_KEY,
    kept: 'export const A = () => rows.map((row, i) => <li key={row.i} />)',
    broken: 'export const A = () => rows.map((row, i) => <li key={`${row.id}-${i}`} />)',
    line: 1,
  },
  {
    rule: NO_INDEX_KEY,
    kept: 'export const A = () => rows.map((row, index) => {\n  const at = row.id\n  return <li key={at} />\n})',
    broken: 'export const A = () => rows.map((row, index) => {\n  const at = index\n  return <li key={at} />\n})',
    line: 3,
  },
  {
    rule: NO_INDEX_KEY,
    kept: 'export const A = () => rows.map((row, index) => {\n  const at = row.id\n  const id = `row-${at}`\n  return <li key={id} />\n})',
    broken: 'export const A = () => rows.map((row, index) => {\n  const at = index\n  const id = `row-${at}`\n  return <li key={id} />\n})',
    line: 4,
  },
  {
    rule: NO_STYLE_PROP,
    kept: "export const A = () => <p className='dx-note'>a</p>",
    broken: "export const A = () => <p style={{ color: 'red' }}>a</p>",
    line: 1,
  },
  { rule: NO_STYLE_PROP, kept: 'export const A = () => <p title="style">a</p>', broken: 'export const A = () => <Card style={styles} />', line: 1 },
]

describe('the screens are cut into small parts', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, parseSample)

  it('proof: a .ts file may hold 200 lines of code, not 201', () => {
    expect(FILE_SIZE.find(parseSample(lines(200, 'step()'), 'sample.ts'))).toEqual([])
    expect(FILE_SIZE.find(parseSample(lines(201, 'step()'), 'sample.ts'))).toHaveLength(1)
  })

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of SIZE_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
  for (const rule of COMPONENT_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files.filter((file) => isComponentFile(file.path)), EXCEPTIONS)))
  }
})
