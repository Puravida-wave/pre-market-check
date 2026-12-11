// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { parseMany } from '@shared/rules/samples'
import { isTestCode, readFrontendFile, readSources } from './source'
import { parse, parseSample, type Parsed } from '@shared/rules/syntax'
import {
  EVERY_SCREEN_IS_LAZY, ONE_ROUTE_TABLE, ROUTE_RULES, SCREENS_ARE_ONLY_LOADED_LAZILY, THE_BAR_IS_BUILT_FROM_THE_TABLE, THE_SIZE_WARNING_STAYS_ON,
  tableHoldsScreensOf,
} from './routes.rules'
import { SCREEN_IDS } from './screens'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const ENTRIES = SCREEN_IDS.map((id) => `  { id: '${id}', label: '${id}', load: () => import('../features/${id}/S') },`).join('\n')
const ALL = `//// app/screens.ts\nexport const SCREENS = [\n${ENTRIES}\n] as const`
const ONE_LESS = ALL.replace("  { id: 'evals', label: 'evals', load: () => import('../features/evals/S') },\n", '')
const WITH_ONE_MORE = ALL.replace('] as const', "  { id: 'extra', label: 'extra', load: () => import('../features/extra/S') },\n] as const")
/** A guide as the contract writes it: the top bar names its tabs in bold, then each screen has its row with its address. */
const GUIDE_OF = (ids: readonly string[]): string => [
  `| The top bar | The product's name; the tabs, ${ids.map((id) => `**${id}**`).join(', ')}; the day's date |`,
  ...ids.map((id) => `| **${id}** (\`#/${id}\`) | What it shows |`),
].join('\n')
const AS_LISTED = tableHoldsScreensOf(() => GUIDE_OF(SCREEN_IDS))
const WITH_ONE_MORE_LISTED = tableHoldsScreensOf(() => GUIDE_OF([...SCREEN_IDS, 'extra']))
const TABS_REORDERED = tableHoldsScreensOf(() => GUIDE_OF([...SCREEN_IDS].reverse()))

/** A small table, the router that hands it to the layout, and the bar that draws a tab for each screen it is given. */
const TABLE = "//// app/screens.ts\nexport const SCREENS = [\n  { id: 'board', label: 'Board', load: () => import('../features/board/S') },\n]"
const ROUTER = "//// app/router.tsx\nimport { SCREENS, type Screen } from './screens'\nexport const routes = (screens: Screen[] = SCREENS) => screens"
const BAR = '//// app/layout/Tabs.tsx\nexport const Tabs = ({ screens }) => <ul>{screens.map((screen) => <li key={screen.id} />)}</ul>'
const WHOLE = `${TABLE}\n${ROUTER}\n${BAR}`
const HAND_WRITTEN_BAR = '//// app/layout/Tabs.tsx\nexport const Tabs = () => <ul><li>Board</li></ul>'
const STATIC = "//// app/router.tsx\nimport { S } from '../features/board/S'"
const TESTED = "//// features/board/S.test.tsx\nimport { S } from './S'"
const PART = (specifier: string): string => `//// features/board/P.tsx\nimport { x } from '${specifier}'`

const PROOFS: Proof<Parsed[]>[] = [
  { rule: ONE_ROUTE_TABLE, kept: ALL, broken: `${ALL}\nexport const MORE = [1, 2]`, line: 1 },
  { rule: ONE_ROUTE_TABLE, kept: ALL, broken: '//// other.ts\nexport const A = [1]', line: 1 },
  { rule: AS_LISTED, kept: ALL, broken: ONE_LESS, line: 1 },
  { rule: AS_LISTED, kept: ALL, broken: WITH_ONE_MORE, line: 1 },
  { rule: WITH_ONE_MORE_LISTED, kept: WITH_ONE_MORE, broken: ALL, line: 1 },
  { rule: EVERY_SCREEN_IS_LAZY, kept: TABLE, broken: TABLE.replace(", load: () => import('../features/board/S')", ''), line: 2 },
  { rule: EVERY_SCREEN_IS_LAZY, kept: TABLE, broken: TABLE.replace("load: () => import('../features/board/S')", 'Component: Board'), line: 2 },
  { rule: THE_BAR_IS_BUILT_FROM_THE_TABLE, kept: WHOLE, broken: WHOLE.replace(ROUTER, '//// app/router.tsx\nexport const routes = () => []'), line: 1 },
  { rule: THE_BAR_IS_BUILT_FROM_THE_TABLE, kept: WHOLE, broken: WHOLE.replace(BAR, HAND_WRITTEN_BAR), line: 1 },
  { rule: THE_BAR_IS_BUILT_FROM_THE_TABLE, kept: WHOLE, broken: WHOLE.replace(', type Screen', '').replace('SCREENS', 'ALL'), line: 1 },
  { rule: THE_BAR_IS_BUILT_FROM_THE_TABLE, kept: WHOLE, broken: WHOLE.replace('//// app/layout/Tabs.tsx', '//// features/a/Tabs.tsx'), line: 1 },
  { rule: SCREENS_ARE_ONLY_LOADED_LAZILY, kept: `${WHOLE}\n${TESTED}`, broken: `${WHOLE}\n${STATIC}`, line: 1 },
  { rule: SCREENS_ARE_ONLY_LOADED_LAZILY, kept: `${WHOLE}\n${PART('./x')}`, broken: `${WHOLE}\n${PART('./S')}`, line: 1 },
  { rule: TABS_REORDERED, kept: ALL.replace(ENTRIES, ENTRIES.split('\n').reverse().join('\n')), broken: ALL, line: 1 },
]

const CONFIG_PROOFS: Proof<Parsed>[] = [
  {
    rule: THE_SIZE_WARNING_STAYS_ON,
    kept: 'export default { build: { sourcemap: false } }',
    broken: 'export default {\n  build: { chunkSizeWarningLimit: 700 },\n}',
    line: 2,
  },
  {
    rule: THE_SIZE_WARNING_STAYS_ON,
    kept: 'export default { build: { sourcemap: false } }',
    broken: 'export default {\n  build: { rollupOptions: { onwarn: () => {} } },\n}',
    line: 2,
  },
  {
    rule: THE_SIZE_WARNING_STAYS_ON,
    kept: 'export default { build: { sourcemap: false } }',
    broken: 'export default {\n  build: { rollupOptions: { onLog(level) { return level } } },\n}',
    line: 2,
  },
]

describe('the route table is the one list of the screens', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, parseMany)
  proveBothWays(CONFIG_PROOFS, parseSample)

  it('proof: a guide that cannot be read, or that lists no screen, is a failure and never a pass', () => {
    expect(tableHoldsScreensOf(() => undefined).find(parseMany(ALL))).toHaveLength(1)
    expect(tableHoldsScreensOf(() => 'a guide with no table of screens').find(parseMany(ALL))).toHaveLength(1)
  })

  const files = readSources(['.ts', '.tsx']).filter((file) => !isTestCode(file.path)).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of ROUTE_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, [files], EXCEPTIONS)))
  }
  it(THE_SIZE_WARNING_STAYS_ON.sentence, () => expectNone(offences(THE_SIZE_WARNING_STAYS_ON, [parse(readFrontendFile('vite.config.ts'))], EXCEPTIONS)))
})
