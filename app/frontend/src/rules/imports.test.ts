// @vitest-environment node
import { describe, it } from 'vitest'
import { IMPORT_RULES, LIB_HAS_NO_COMPONENT, LOW_LAYERS_STAY_LOW, NO_SIBLING_SCREEN, NO_TEST_CODE_IN_THE_PAGE } from './imports.rules'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { parseOne } from '@shared/rules/samples'
import { readSources } from './source'
import { parse, type Parsed } from '@shared/rules/syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const PROOFS: Proof<Parsed>[] = [
  {
    rule: NO_SIBLING_SCREEN,
    kept: [
      '//// features/a/A.tsx',
      "import { x } from './parts/X'",
      "import { t } from '../tools/useTools'",
      "import { w } from '../who/useWho'",
      "import { f } from '../file/FileViewer'",
    ].join('\n'),
    broken: "//// features/a/A.tsx\nimport { x } from './parts/X'\nimport { b } from '../b/B'",
    line: 2,
  },
  {
    rule: NO_SIBLING_SCREEN,
    kept: "//// app/screens.ts\nconst load = () => import('../features/a/A')",
    broken: "//// features/a/A.tsx\nconst load = () => import('../b/B')",
    line: 1,
  },
  {
    rule: NO_SIBLING_SCREEN,
    kept: "//// features/a/parts/X.tsx\nimport { y } from '../Y'\nimport { c } from '../../../components/C'",
    broken: "//// features/tools/Tool.tsx\nimport { y } from '../a/Y'",
    line: 1,
  },
  {
    rule: NO_SIBLING_SCREEN,
    kept: "//// features/a/A.test.tsx\nimport { x } from '../tools/test/answers'",
    broken: "//// features/a/A.test.tsx\nimport { b } from '../b/test/answers'",
    line: 1,
  },
  {
    rule: LOW_LAYERS_STAY_LOW,
    kept: "//// lib/hash.ts\nimport { x } from '../api/types'\nimport { r } from 'react'",
    broken: "//// lib/hash.ts\nimport { x } from '../api/types'\nimport { b } from '../app/layout/Bar'",
    line: 2,
  },
  {
    rule: LOW_LAYERS_STAY_LOW,
    kept: "//// app/layout/Bar.tsx\nimport { x } from '../../components/X'",
    broken: "//// api/client.ts\nconst load = () => import('../features/markets/A')",
    line: 1,
  },
  {
    rule: LIB_HAS_NO_COMPONENT,
    kept: '//// lib/words.ts\nexport const words = (n: number): string => `${n}`',
    broken: '//// lib/Bar.tsx\nexport const x = 1\nexport const Bar = () => <p />',
    line: 2,
  },
  {
    rule: LIB_HAS_NO_COMPONENT,
    kept: '//// components/Bar.tsx\nexport const Bar = () => <p />',
    broken: '//// lib/Bar.tsx\nexport function Bar() { return <p /> }',
    line: 1,
  },
  {
    rule: NO_TEST_CODE_IN_THE_PAGE,
    kept: "//// features/a/A.test.tsx\nimport { open } from '../../test/open'",
    broken: "//// features/a/A.tsx\nimport { answers } from '../../test/answers'",
    line: 1,
  },
  {
    rule: NO_TEST_CODE_IN_THE_PAGE,
    kept: "//// features/a/test/aPage.ts\nimport { open } from '../../../test/open'\nimport { answers } from './answers'",
    broken: "//// features/a/A.tsx\nimport { answers } from './test/answers'",
    line: 1,
  },
  {
    rule: NO_TEST_CODE_IN_THE_PAGE,
    kept: "//// features/a/A.tsx\nimport { tested } from './testing/tested'",
    broken: "//// features/a/answers.ts\nimport { open } from '../../test/open'",
    line: 1,
  },
  {
    rule: NO_TEST_CODE_IN_THE_PAGE,
    kept: "//// app/layout/Bar.tsx\nimport { x } from '../../lib/x'",
    broken: "//// app/layout/Bar.tsx\nimport { x } from '../../lib/x'\nimport { y } from '../../test/y'",
    line: 2,
  },
]

describe('every part stays in its layer', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(PROOFS, parseOne)

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of IMPORT_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
