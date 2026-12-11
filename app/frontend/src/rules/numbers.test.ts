// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proofOf, proveBothWays, READS_THE_SOURCE, type Proof } from '@shared/rules/prove'
import { parseOne } from '@shared/rules/samples'
import { NO_NUMBER_FUNCTION, NO_REGROUPED_DIGITS, NO_SUM, NUMBER_RULES, ONLY_TEXT_HELPERS_FROM_FORMAT } from './numbers.rules'
import { readSources } from './source'
import { parse, type Parsed } from '@shared/rules/syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const page = (code: string, path = 'features/markets/Line.tsx'): string => `//// ${path}\n${code}`
const fn = (body: string, params = 'n: number'): string => page(`export const a = (${params}) => ${body}`)
const COUNTS = fn('`${rows.filter(Boolean).length} of ${rows.length}`', 'rows: string[]')
const WORDS = fn("x + ' ' + y + `${x}` + String(1) + x.toUpperCase() + y.slice(1)", 'x: string, y: string')

// What the old rule let pass is proved here as broken: it banned four calls, and left every file called clock or time alone.
const sum = proofOf(NO_SUM)
// lib/counting.ts is the one module that steps a name by one: `name + 1` and `name - 1` there, nothing else there, and nowhere else.
const steps = (code: string, path = 'lib/counting.ts'): string => page(code, path)
const AS_THEY_ARE = steps('export const next = (n: number): number => n + 1\nexport const lastPlace = (count: number): number => count - 1')
const STEPPING: Proof<Parsed>[] = [
  sum(AS_THEY_ARE, steps('export const next = (n: number): number => n + 1', 'lib/keys.ts')),
  sum(AS_THEY_ARE, steps('export const lastPlace = (count: number): number => count - 1', 'features/markets/Line.tsx')),
  sum(AS_THEY_ARE, steps('export const twice = (count: number): number => count * 2')),
  sum(AS_THEY_ARE, steps('export const both = (a: number, b: number): number => a + b')),
  sum(AS_THEY_ARE, steps('export const later = (n: number): number => n + 2')),
  sum(AS_THEY_ARE, steps('export const first = (n: number): number => 1 + n')),
  sum(AS_THEY_ARE, steps('export const up = (n: number): number => n++')),
  sum(AS_THEY_ARE, steps('export const back = (rows: string[]): number => rows.length - 1')),
]
const SUMS: Proof<Parsed>[] = [
  sum(COUNTS, fn('n - m', 'n: number, m: number')),
  sum(WORDS, page('const ok = 1\nexport const a = (n: number) => n + 1'), 2),
  sum(WORDS, fn('rows.reduce((sum, row) => sum + row.size, 0)', 'rows: { size: number }[]')),
  sum(COUNTS, fn('n / m', 'n: number, m: number')),
  sum(COUNTS, fn('n % 60')),
  sum(COUNTS, fn('n * 100')),
  sum(COUNTS, page('export const a = (n: number) => {\n  let t = 0\n  t += n\n  return t\n}'), 3),
  sum(COUNTS, page('export const a = (n: number) => {\n  let t = n\n  t++\n  return t\n}'), 3),
  sum(fn('rows.at(-1)', 'rows: string[]'), fn('-n')),
  sum(COUNTS, fn('+text', 'text: string')),
  sum(COUNTS, fn('n | 0')),
  sum(page('export const a = (n: number) => n - 1', 'lib/a.test.ts'), page('export const a = (n: number) => n - 1', 'lib/time.ts')),
  sum(fn('`${n}`'), page('export const a = (n: number) => n / 60', 'lib/clock.ts')),
  ...STEPPING,
]

const call = proofOf(NO_NUMBER_FUNCTION)
const PLAIN = fn('`${n}`')
const FUNCTIONS: Proof<Parsed>[] = [
  call(fn('Number.isInteger(n)', 'n: unknown'), fn('n.toFixed(1)')),
  call(PLAIN, fn('Math.round(n)')),
  call(PLAIN, fn('Math.max(...n)', 'n: number[]')),
  call(PLAIN, fn('Math.abs(n)')),
  call(fn('t.trim()', 't: string'), fn('parseInt(t, 10)', 't: string')),
  call(fn('t.trim()', 't: string'), fn('Number(t)', 't: string')),
  call(fn('t.trim()', 't: string'), fn('parseFloat(t)', 't: string')),
  call(PLAIN, fn('n.toLocaleString()')),
  call(page('export const a = new Date(0)'), page("export const a = new Intl.NumberFormat('en')")),
  call(page('export const a = Math.floor(2.5)', 'app/layout/Bar.test.tsx'), page('export const a = Math.floor(2.5)', 'lib/clock.ts')),
  call(page('export const a = 1', 'lib/time.ts'), page('export const a = Math.ceil(2.5)', 'lib/time.ts')),
]

const from = (names: string, path = 'features/markets/Line.tsx'): string => page(`import { ${names} } from '@shared/lib/format'`, path)
const helper = proofOf(ONLY_TEXT_HELPERS_FROM_FORMAT)
const HELPERS: Proof<Parsed>[] = [
  helper(from('plural, formatUtc, joinNatural'), from('plural, bigNumbers')),
  helper(from('capital'), from('durationText')),
  helper(from('capital'), from('num')),
  helper(from('roleWords'), page("import * as format from '@shared/lib/format'")),
  helper(page("import { bigNumbers } from './format'", 'lib/words.ts'), from('shortSha, num as figure')),
  helper(page("import { bigNumbers } from '@shared/lib/format'", 'app/layout/Bar.test.tsx'), from('num')),
]

const digits = proofOf(NO_REGROUPED_DIGITS)
const DIGITS: Proof<Parsed>[] = [
  digits(fn("t.replace(/\\s+/g, ' ')", 't: string'), fn("t.replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',')", 't: string')),
  digits(fn('/^\\d+$/.test(t)', 't: string'), fn('t.replaceAll(/[0-9]+/g, (n) => n)', 't: string')),
]

describe('the page takes what the server says and works out no number', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays([...SUMS, ...FUNCTIONS, ...HELPERS, ...DIGITS], parseOne)

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of NUMBER_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
