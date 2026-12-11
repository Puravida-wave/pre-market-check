// @vitest-environment node
import { describe, it } from 'vitest'
import { place, type Placed } from './layout'
import { offences } from './offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from './prove'
import { parseMany, parseOne } from './samples'
import { EVERY_SAMPLE_IS_RENDERED, EVERY_SHARED_PART_HAS_A_SAMPLE, SAMPLE_IMPORTS_SHARED_AND_REACT, sampledFiles } from './samples.rules'
import type { Parsed } from './syntax'
import { isSample, readParsed } from './tree'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const readAll = (sample: string): Placed<Parsed>[] => parseMany(sample).map((file) => place(file))
const readOne = (sample: string): Placed<Parsed> => place(parseOne(sample))

const BUTTON = '//// shared/ui/Button.tsx\nexport function Button() { return <button /> }'
const SAMPLE = '//// shared/ui/Button.sample.tsx\nimport { Button } from "./Button"\nexport function ButtonSample() { return <Button /> }'
const RENDER_IMPORT = "import { render } from '@testing-library/react'"
const RENDERS = (imported: string, call: string): string => `//// shared/ui/Button.test.tsx\n${RENDER_IMPORT}\n${imported}\nit('draws', () => { ${call} })`

const HAS_SAMPLE: Proof<Placed<Parsed>[]>[] = [
  { rule: EVERY_SHARED_PART_HAS_A_SAMPLE, kept: `${BUTTON}\n${SAMPLE}`, broken: `${BUTTON}\nexport const Notice = () => <p />\n${SAMPLE}`, line: 2 },
  {
    rule: EVERY_SHARED_PART_HAS_A_SAMPLE,
    kept: '//// shared/hooks/useRead.ts\nexport function useRead() { return 1 }\n//// shared/hooks/useRead.sample.tsx\nexport const Sample = () => <p />',
    broken: '//// shared/hooks/useRead.ts\nconst x = 1\nexport function useRead() { return 1 }',
    line: 2,
  },
  {
    rule: EVERY_SHARED_PART_HAS_A_SAMPLE,
    kept: '//// shared/lib/words.tsx\nexport const Words = () => <p />\n//// shared/ui/Button.test.tsx\nexport const Draw = () => <p />',
    broken: `${BUTTON}\n//// shared/ui/Other.tsx\nexport default function Other() { return <p /> }`,
    line: 1,
  },
]

const IS_RENDERED: Proof<Placed<Parsed>[]>[] = [
  {
    rule: EVERY_SAMPLE_IS_RENDERED,
    kept: `${SAMPLE}\n${RENDERS("import { ButtonSample } from './Button.sample'", 'render(<ButtonSample />)')}`,
    broken: `${SAMPLE}\n${RENDERS("import { ButtonSample } from './Button.sample'", 'render(<p />)')}`,
    line: 1,
  },
  {
    rule: EVERY_SAMPLE_IS_RENDERED,
    kept: `${SAMPLE}\n${RENDERS("import Drawn from './Button.sample'", 'render(<Drawn />)')}`,
    broken: `${SAMPLE}\n${RENDERS("import { ButtonSample } from './Button.sample'", 'ButtonSample()')}`,
    line: 1,
  },
  {
    rule: EVERY_SAMPLE_IS_RENDERED,
    kept: `${SAMPLE}\n${RENDERS("import { ButtonSample as Shown } from './Button.sample'", 'render(<div><Shown /></div>)')}`,
    broken: `${SAMPLE}\n${RENDERS("import { Button } from './Button'", 'render(<Button />)')}`,
    line: 1,
  },
]

const IMPORTS: Proof<Placed<Parsed>>[] = [
  {
    rule: SAMPLE_IMPORTS_SHARED_AND_REACT,
    kept: "//// shared/ui/Button.sample.tsx\nimport { useState } from 'react'\nimport { Button } from './Button'\nimport { states } from '../lib/states'",
    broken: "//// shared/ui/Button.sample.tsx\nimport { useState } from 'react'\nimport { api } from '../../practice/api/client'",
    line: 2,
  },
  {
    rule: SAMPLE_IMPORTS_SHARED_AND_REACT,
    kept: "//// shared/ui/Button.sample.tsx\nimport { jsx } from 'react/jsx-runtime'",
    broken: "//// shared/ui/Button.sample.tsx\nimport { Button } from './Button'\nimport axios from 'axios'",
    line: 2,
  },
  {
    rule: SAMPLE_IMPORTS_SHARED_AND_REACT,
    kept: "//// components/Button.sample.tsx\nimport { Button } from './Button'",
    broken: "//// shared/ui/Button.sample.tsx\nimport { Button } from './Button'\nimport { x } from '../../practice/x'",
    line: 2,
  },
  {
    rule: SAMPLE_IMPORTS_SHARED_AND_REACT,
    kept: "//// shared/ui/Button.tsx\nimport axios from 'axios'",
    broken: "//// shared/ui/Button.sample.tsx\nimport { x } from '../../practice/x'",
    line: 1,
  },
]

describe('every shared part has a sample, and a test runs every sample', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(HAS_SAMPLE, readAll)
  proveBothWays(IS_RENDERED, readAll)
  proveBothWays(IMPORTS, readOne)

  describe('under the layout of the guide', () => {
    const files = readParsed()
    it('holds components and hooks that need a sample', () => expectFound('component or hook of shared', sampledFiles(files).length))
    it(EVERY_SHARED_PART_HAS_A_SAMPLE.sentence, () => expectNone(offences(EVERY_SHARED_PART_HAS_A_SAMPLE, [files], EXCEPTIONS)))
    it(EVERY_SAMPLE_IS_RENDERED.sentence, () => expectNone(offences(EVERY_SAMPLE_IS_RENDERED, [files], EXCEPTIONS)))
    const samples = files.filter((file) => isSample(file.path))
    it(SAMPLE_IMPORTS_SHARED_AND_REACT.sentence, () => expectNone(offences(SAMPLE_IMPORTS_SHARED_AND_REACT, samples, EXCEPTIONS)))
  })
})
