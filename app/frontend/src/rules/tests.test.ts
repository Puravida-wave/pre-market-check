// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { parseOne } from '@shared/rules/samples'
import { isTestCode, readSources } from './source'
import { parse, type Parsed } from '@shared/rules/syntax'
import { EVERY_TEST_CHECKS_SOMETHING as CHECKS } from './checks.rules'
import { NO_ONLY_NO_SKIP, NO_SNAPSHOT, NO_WAITING_BY_TIMEOUT, TEST_RULES, THE_FAKE_SERVER } from './tests.rules'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const CHECKED = "it('says', () => {\n  expect(a).toBe(1)\n})"
const HELPER = 'function expectOk() {\n  expect(a).toBe(1)\n}'

const CHECK_PROOFS: Proof<Parsed>[] = [
  { rule: CHECKS, kept: CHECKED, broken: "it('says', () => {\n  render()\n})", line: 1 },
  { rule: CHECKS, kept: "it('says', () => expectNone([]))", broken: "it('says', () => shows(id))", line: 1 },
  { rule: CHECKS, kept: CHECKED, broken: "it('says', () => {\n  expect(a)\n})", line: 1 },
  { rule: CHECKS, kept: CHECKED, broken: "it('says', async () => {\n  await screen.findByText('x')\n})", line: 1 },
  { rule: CHECKS, kept: CHECKED, broken: "test('says', () => {\n  expect.anything()\n})", line: 1 },
  { rule: CHECKS, kept: CHECKED, broken: "it('says', () => {\n  expect(true).toBe(true)\n})", line: 2 },
  { rule: CHECKS, kept: "it('says', () => {\n  expect(a).toBe(true)\n})", broken: "it('says', () => {\n  expect(1).toBeGreaterThan(0)\n})", line: 2 },
  { rule: CHECKS, kept: HELPER, broken: 'function expectOk() {\n  render()\n}', line: 1 },
  { rule: CHECKS, kept: "const assertOk = () => {\n  throw new Error('no')\n}", broken: 'const assertOk = () => render()', line: 1 },
  {
    rule: CHECKS,
    kept: "it.each([1, 2])('says', (n) => {\n  expect(n).toBeGreaterThan(0)\n})",
    broken: "it.each([1, 2])('says', (n) => {\n  render(n)\n})",
    line: 1,
  },
  {
    rule: CHECKS,
    kept: "it('says', async () => {\n  await waitFor(() => expect(a).toBe(1))\n})",
    broken: "it('says', async () => {\n  await waitFor(() => render())\n})",
    line: 1,
  },
  { rule: CHECKS, kept: "describe('says', () => {\n  setUp()\n})", broken: "it('says', () => {\n  setUp()\n})", line: 1 },
]

const PROOFS: Proof<Parsed>[] = [
  ...CHECK_PROOFS,
  { rule: NO_ONLY_NO_SKIP, kept: "it('says', () => {})\nconst only = [1].filter(Boolean)", broken: "it('a', () => {})\nit.only('says', () => {})", line: 2 },
  { rule: NO_ONLY_NO_SKIP, kept: "describe('a', () => {})", broken: "describe.skip('a', () => {})", line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: "it('a', () => {})", broken: "it.skipIf(true)('a', () => {})", line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: "it('a', () => {})", broken: "xit('a', () => {})", line: 1 },
  { rule: NO_SNAPSHOT, kept: 'expect(a).toEqual(b)', broken: 'expect(a).toMatchSnapshot()', line: 1 },
  { rule: NO_SNAPSHOT, kept: 'expect(a).toBe(1)', broken: 'const ok = 1\nexpect(a).toMatchInlineSnapshot(`x`)', line: 2 },
  {
    rule: NO_WAITING_BY_TIMEOUT,
    kept: 'vi.useFakeTimers()\nvi.advanceTimersByTime(500)',
    broken: 'await new Promise((done) => setTimeout(done, 500))',
    line: 1,
  },
  { rule: NO_WAITING_BY_TIMEOUT, kept: 'await waitFor(() => expect(a).toBe(1))', broken: 'const ok = 1\nwindow.setTimeout(ok, 5)', line: 2 },
  {
    rule: NO_WAITING_BY_TIMEOUT,
    kept: "const key = rows['name']",
    broken: "const ok = 1\nglobalThis['setTimeout'](ok, 5)",
    line: 2,
  },
]

// The fake server's `delayMs` is the one timer: it passes by its exact path, and the same code anywhere else still fails.
const DELAY = 'export const wait = (ms: number) => new Promise((done) => setTimeout(done, ms))'
const FAKE_SERVER_PROOFS: Proof<Parsed>[] = [
  { rule: NO_WAITING_BY_TIMEOUT, kept: `//// ${THE_FAKE_SERVER}\n${DELAY}`, broken: `//// test/other.ts\n${DELAY}`, line: 1 },
  { rule: NO_WAITING_BY_TIMEOUT, kept: `//// ${THE_FAKE_SERVER}\n${DELAY}`, broken: `//// features/a/A.test.tsx\n${DELAY}`, line: 1 },
  { rule: NO_WAITING_BY_TIMEOUT, kept: `//// ${THE_FAKE_SERVER}\n${DELAY}`, broken: `//// features/a/test/fakeServer.ts\n${DELAY}`, line: 1 },
  { rule: NO_WAITING_BY_TIMEOUT, kept: `//// ${THE_FAKE_SERVER}\n${DELAY}`, broken: `//// test/fakeServer.test.ts\n${DELAY}`, line: 1 },
]

const SWITCH_PROOFS: Proof<Parsed>[] = [
  { rule: NO_ONLY_NO_SKIP, kept: "it('a', { timeout: 5 }, () => {})", broken: "it('a', { skip: true }, () => {})", line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: "it('a', () => {})", broken: "it.fails('a', () => {})", line: 1 },
  {
    rule: NO_ONLY_NO_SKIP,
    kept: "it('a', (context) => {\n  expect(context.task).toBeDefined()\n})",
    broken: "it('a', (context) => {\n  context.skip()\n})",
    line: 2,
  },
  { rule: NO_ONLY_NO_SKIP, kept: "it('a', ({ task }) => {\n  expect(task).toBeDefined()\n})", broken: "it('a', ({ skip }) => {\n  skip()\n})", line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: "import { describe, it } from 'vitest'", broken: "import { expect, it as spec } from 'vitest'", line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: 'const spec = other', broken: 'const spec = it', line: 1 },
  { rule: NO_ONLY_NO_SKIP, kept: "it.each([1])('a', () => {})", broken: "it.each([])('a', () => {})", line: 1 },
]

const CHECK_SOUNDNESS_PROOFS: Proof<Parsed>[] = [
  { rule: CHECKS, kept: "it('says', () => {\n  expect(page()).toBe(first)\n})", broken: "it('says', () => {\n  expect(page()).toBe(page())\n})", line: 2 },
  {
    rule: CHECKS,
    kept: "it('says', () => {\n  const two = count()\n  expect(two).toBe(2)\n})",
    broken: "it('says', () => {\n  const two = 1 + 1\n  expect(two).toBe(2)\n})",
    line: 3,
  },
  {
    rule: CHECKS,
    kept: "const two = 2\nit('says', () => {\n  const two = count()\n  expect(two).toBe(2)\n})",
    broken: "it('says', () => {\n  expect([1, 'a']).toEqual(rows)\n})",
    line: 2,
  },
  {
    rule: CHECKS,
    kept: "it('says', () => {\n  const said: string[] = []\n  run(said)\n  expect(said).toEqual(['a'])\n})",
    broken: "it('says', () => {\n  const said = 'a'\n  expect(said).toEqual('a')\n})",
    line: 3,
  },
  {
    rule: CHECKS,
    kept: "it('says', () => {\n  expect(a).toBe(1)\n  if (b) return\n  expect(c).toBe(2)\n})",
    broken: "it('says', () => {\n  if (b) return\n  expect(a).toBe(1)\n})",
    line: 2,
  },
  {
    rule: CHECKS,
    kept: "it('says', () => {\n  const pick = () => {\n    return 1\n  }\n  expect(pick()).toBe(2)\n})",
    broken: "it('says', async () => {\n  return\n  expect(a).toBe(1)\n})",
    line: 2,
  },
]

describe('the tests of the screens are sound', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays([...PROOFS, ...FAKE_SERVER_PROOFS, ...SWITCH_PROOFS, ...CHECK_SOUNDNESS_PROOFS], parseOne)

  const files = readSources(['.ts', '.tsx']).filter((file) => isTestCode(file.path)).map(parse)
  it('reads the test code it holds', () => expectFound('test file', files.length))
  for (const rule of TEST_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
