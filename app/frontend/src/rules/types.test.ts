// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proofOf, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { readSources } from './source'
import { parseOne } from '@shared/rules/samples'
import { parse, type Parsed } from '@shared/rules/syntax'
import { NO_ANY, NO_CAST, NO_JSON_OUTSIDE_THE_API, NO_NON_NULL, NO_SWITCHED_OFF_CHECK, TYPE_RULES } from './types.rules'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const PROOFS: Proof<Parsed>[] = [
  { rule: NO_ANY, kept: 'export const a: unknown = 1', broken: 'const ok = 1\nexport const a: any = ok', line: 2 },
  { rule: NO_CAST, kept: 'export const a = [1] as const', broken: 'const ok = 1\nexport const a = ok as number', line: 2 },
  { rule: NO_CAST, kept: 'export const a = { b: 1 } satisfies object', broken: 'export const a = JSON.parse("1") as unknown as string', line: 1 },
  { rule: NO_NON_NULL, kept: 'export const a = (b?: string) => b ?? ""', broken: 'export const a = (b?: string) => b!', line: 1 },
  { rule: NO_NON_NULL, kept: 'let late: string | undefined', broken: 'const ok = 1\nlet late!: string', line: 2 },
  { rule: NO_NON_NULL, kept: 'class A { late = "" }', broken: 'class A {\n  late!: string\n}', line: 2 },
  {
    rule: NO_SWITCHED_OFF_CHECK,
    kept: '// the check is on\nexport const a = 1',
    broken: 'export const b = 1\n// @ts-ignore\nexport const a: number = ""',
    line: 2,
  },
  { rule: NO_SWITCHED_OFF_CHECK, kept: 'export const a = 1', broken: '/* eslint-disable no-console */\nexport const a = 1', line: 1 },
  { rule: NO_SWITCHED_OFF_CHECK, kept: 'export const a = "@ts-ignore in a string"', broken: '// @ts-expect-error\nexport const a = 1', line: 1 },
]

// Only the client in api/ asks the network and reads what it answers; a test that stands in for the server is test code.
const ONLY_THE_API_ASKS: Proof<Parsed>[] = [
  proofOf(NO_JSON_OUTSIDE_THE_API)(
    '//// api/http.ts\nexport const get = async (url: string) => (await fetch(url)).json()\nexport const read = (text: string) => JSON.parse(text)',
    '//// features/a/A.tsx\nexport const read = (text: string) => JSON.parse(text)',
  ),
  proofOf(NO_JSON_OUTSIDE_THE_API)(
    '//// features/a/A.tsx\nexport const text = (value: object) => JSON.stringify(value)',
    '//// lib/a.ts\nexport const read = async (response: Response) => response.json()',
  ),
  proofOf(NO_JSON_OUTSIDE_THE_API)(
    '//// features/a/A.tsx\nexport const load = (client: { fetchQuery: () => void }) => client.fetchQuery()',
    '//// features/a/A.tsx\nexport const load = () => fetch("/api/a")',
  ),
  proofOf(NO_JSON_OUTSIDE_THE_API)(
    '//// features/a/test/server.ts\nexport const get = () => fetch("/api/a")',
    '//// app/a.ts\nexport const get = () => window.fetch("/api/a")',
  ),
  proofOf(NO_JSON_OUTSIDE_THE_API)(
    '//// features/a/A.test.tsx\nexport const body = (text: string) => JSON.parse(text)',
    '//// app/a.ts\nexport const ask = () => new XMLHttpRequest()',
  ),
]

// A test is code that a desk will copy: it keeps the rules of the types as the page does.
const TESTS_KEEP_THEM_TOO: Proof<Parsed>[] = [
  proofOf(NO_CAST)(
    '//// app/layout/bar.test.tsx\nexport const a = el instanceof HTMLElement',
    '//// app/layout/bar.test.tsx\nexport const a = el as HTMLElement',
  ),
  proofOf(NO_ANY)('//// lib/a.test.ts\nexport const a: unknown = 1', '//// lib/a.test.ts\nexport const a: any = 1'),
  proofOf(NO_NON_NULL)('//// lib/a.test.ts\nexport const a = b ?? 1', '//// test/a.ts\nexport const a = b!'),
]

describe('the types are never switched off', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays([...PROOFS, ...ONLY_THE_API_ASKS, ...TESTS_KEEP_THEM_TOO], parseOne)

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of TYPE_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
