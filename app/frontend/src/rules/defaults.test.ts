// @vitest-environment node
import { describe, it } from 'vitest'
import { NO_DEFAULT_FOR_A_REQUIRED_FIELD } from './defaults.rules'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proofOf, proveBothWays, READS_THE_SOURCE, type Proof } from '@shared/rules/prove'
import { parseOne } from '@shared/rules/samples'
import { readSources } from './source'
import { parse, type Parsed } from '@shared/rules/syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const page = (code: string, path = 'features/markets/Line.tsx'): string => `//// ${path}\n${code}`
const normalise = (code: string): string => page(code, 'api/normalise/a.ts')
const KEPT = page("export const a = (x?: string) => x ?? null\nexport const b = (x: string[]) => x.length === 0 ? 'none' : x.join(', ')")
const proof = proofOf(NO_DEFAULT_FOR_A_REQUIRED_FIELD)

// What the old rule let pass is proved here as broken: it looked only in api/normalise, and only at ?? and || with a literal.
const OPERATOR: Proof<Parsed>[] = [
  proof(KEPT, normalise('const ok = 1\nexport const a = (x?: string[]) => x ?? []'), 2),
  proof(KEPT, normalise("export const a = (x?: string) => x || ''")),
  proof(KEPT, normalise('export const a = (x?: object) => x || {}')),
  proof(KEPT, page('export const a = (x?: number) => x ?? 0', 'lib/a.ts')),
  proof(KEPT, page('export const a = (c: Record<string, number>, s: string) => c[s] ?? 0')),
  proof(KEPT, page('export const a = (r?: { items: string[] }) => r?.items ?? []', 'app/layout/Bar.tsx')),
  proof(KEPT, page('export const a = (x?: boolean) => x ?? false')),
  proof(page("export const a = (x?: string) => x || 'not set'"), normalise("export const a = (x?: string) => x ?? 'unknown'")),
  proof(page('export const a = (x?: number) => x ?? 0', 'api/normalise/a.test.ts'), page('export const a = (x?: number) => x ?? 0')),
]

const A_LIMIT = page('const LIMIT = 8\nexport const a = (x?: number) => x ?? read(LIMIT)')
const NAMED: Proof<Parsed>[] = [
  proof(A_LIMIT, page('const NONE: string[] = []\nexport const a = (x?: string[]) => x ?? NONE'), 2),
  proof(KEPT, page("import { EMPTY } from './empty'\nexport const a = (x?: string[]) => x ?? EMPTY"), 2),
  proof(KEPT, page('const missing = 0\nexport const a = (x?: number) => x || missing'), 2),
]

const LEFT_OUT = page("export const a = (at?: string) => (at ? `at ${at}` : '')\nexport const b = (note?: string) => (note ? { note } : {})")
const TERNARY: Proof<Parsed>[] = [
  proof(LEFT_OUT, page('export const a = (at?: string) => (at ? at : [])')),
  proof(page("export const a = (ok: boolean) => ok ? 'yes' : 'no'"), page('export const a = (x?: number) => (x === undefined ? 0 : x)')),
  proof(page("export const a = (open: boolean, label: string) => open ? label : ''"), page('export const a = (rows?: string[]) => (rows ? rows : [])')),
  proof(KEPT, page('export const a = (rows?: string[]) => (rows ? rows.length : 0)')),
  proof(KEPT, page('export const a = (x: number | null) => (x !== null ? x : 0)')),
  proof(KEPT, page("export const a = (x?: string) => (typeof x === 'undefined' ? '' : x)")),
]

const PARAMETERS: Proof<Parsed>[] = [
  proof(page("export const a = (size = 'small', open = false) => `${size}${open}`"), page('export function a(rows: string[] = []) {\n  return rows\n}')),
  proof(KEPT, page('export const a = ({ count = 0 }: { count?: number }) => count')),
  proof(KEPT, page("export const a = (name: string = '') => name")),
]

const early = (check: string, result: string): string => `export function a(x?: string[]) {\n  if (${check}) return ${result}\n  return x\n}`
const afterTry = (caught: string): string => `export function a(x: string) {\n  try {\n    return JSON.parse(x)\n  } catch {\n    return ${caught}\n  }\n}`

const RETURNS: Proof<Parsed>[] = [
  proof(page(early('x?.length === 0', '[]')), page(early('x === undefined', '[]')), 2),
  proof(page(early('x === undefined', 'null')), page(early('x == null', '0')), 2),
  proof(page(afterTry('null')), page(afterTry('{}')), 5),
]

describe('a required field has no default, in any file of the page and in any shape', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays([...OPERATOR, ...NAMED, ...TERNARY, ...PARAMETERS, ...RETURNS], parseOne)

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  it(NO_DEFAULT_FOR_A_REQUIRED_FIELD.sentence, () => expectNone(offences(NO_DEFAULT_FOR_A_REQUIRED_FIELD, files, EXCEPTIONS)))
})
