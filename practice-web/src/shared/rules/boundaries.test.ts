// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { APPS_SHARE_AND_NEVER_CROSS, EVERY_FILE_HAS_A_PLACE, NO_STYLE_FOR_THE_APP } from './boundaries.rules'
import type { SourceFile } from './file'
import { place, type Placed } from './layout'
import { offences } from './offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from './prove'
import { parseMany, parseOne } from './samples'
import { readParsed, readTree } from './tree'
import type { Parsed } from './syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

// From practice/chapters or shared/ui the folder of the App is four folders up and then app/frontend/src: src is two folders below the repository.
const APP = '../../../../app/frontend/src'

const CROSSING: Proof<Placed<Parsed>>[] = [
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// practice/chapters/A.tsx\nimport { x } from '../../shared/lib/x'\nimport { y } from '../state/y'\nimport { r } from 'react'",
    broken: `//// practice/chapters/A.tsx\nimport { x } from '../../shared/lib/x'\nimport { a } from '${APP}/lib/a'`,
    line: 2,
  },
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// practice/chapters/A.tsx\nimport { x } from '../../shared/lib/x'\nimport { y } from '../state/y'",
    broken: `//// practice/chapters/A.tsx\nimport { y } from '../state/y'\nexport { d } from '${APP}/lib/time'`,
    line: 2,
  },
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// shared/ui/A.tsx\nimport { b } from './B'\nimport { c } from '../lib/c'",
    broken: `//// shared/ui/A.tsx\nimport { b } from './B'\nimport { d } from '${APP}/lib/d'`,
    line: 2,
  },
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// shared/ui/A.tsx\nimport { b } from './B'\nimport { c } from '../lib/c'",
    broken: "//// shared/ui/A.tsx\nimport { b } from './B'\nimport { p } from '../../practice/state/p'",
    line: 2,
  },
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// shared/ui/A.tsx\nconst load = () => import('./B')",
    broken: `//// shared/ui/A.tsx\nconst load = () => import('${APP}/B')`,
    line: 1,
  },
  {
    rule: APPS_SHARE_AND_NEVER_CROSS,
    kept: "//// shared/ui/A.tsx\nconst load = () => import('./B')",
    broken: "//// shared/ui/A.tsx\nconst load = () => import('../../practice/B')",
    line: 1,
  },
]

const read = (sample: string): Placed<Parsed> => place(parseOne(sample))
const readAll = (sample: string): Placed<Parsed>[] => parseMany(sample).map((file) => place(file))

const PLACES: Proof<Placed<Parsed>[]>[] = [
  {
    rule: EVERY_FILE_HAS_A_PLACE,
    kept: '//// shared/a.ts\nconst a = 1\n//// practice/b.ts\nconst b = 1',
    broken: '//// shared/a.ts\nconst a = 1\n//// chapters/b.ts\nconst b = 1\n//// chapters/c.ts\nconst c = 1',
    line: 1,
  },
  { rule: EVERY_FILE_HAS_A_PLACE, kept: '//// shared/a.ts\nconst a = 1', broken: '//// main.tsx\nconst a = 1', line: 1 },
]

const sheet = (text: string, path = 'practice/styles/a.css'): SourceFile => ({ path, text })

const STYLES: Proof<SourceFile>[] = [
  {
    rule: NO_STYLE_FOR_THE_APP,
    kept: ':root { --page: #fff }\n:root[data-theme="dark"] { --page: #111 }\n/* the App sets data-app in its own sheet */',
    broken: ':root { --page: #fff }\n:root[data-app="desk"] { --page: #f5f5f3; --fg: #1a1a1a }',
    line: 2,
  },
  {
    rule: NO_STYLE_FOR_THE_APP,
    kept: '.a[data-state="open"] { gap: 4px }',
    broken: '@media (max-width: 900px) {\n  html[data-app] .a { gap: 4px }\n}',
    line: 2,
  },
]

describe('the apps and the shared parts keep to their places', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays(CROSSING, read)
  proveBothWays(PLACES, readAll)
  proveBothWays(STYLES, sheet)

  it('proof: a style for the App is found once for each selector that names it, at the line of its first declaration', () => {
    const text = ':root[data-app="desk"] {\n  --page: #f5f5f3;\n  --fg: #1a1a1a\n}\n.a { gap: 1px }\n.b[data-app] { gap: 2px }'
    const found = NO_STYLE_FOR_THE_APP.find(sheet(text))
    expect(found.map((offender) => `${offender.line}: ${offender.found}`)).toEqual(['2: :root[data-app="desk"]', '6: .b[data-app]'])
  })

  it('proof: the files outside every place are counted by the entry of src they lie under', () => {
    const found = EVERY_FILE_HAS_A_PLACE.find(readAll('//// chapters/b.ts\nconst b = 1\n//// chapters/c.ts\nconst c = 1\n//// main.tsx\nconst d = 1'))
    expect(found.map((offender) => `${offender.path}: ${offender.found}`)).toEqual(['chapters: 2 files in no place', 'main.tsx: 1 file in no place'])
  })

  describe('under the layout of the guide', () => {
    const files = readParsed()
    it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
    it(APPS_SHARE_AND_NEVER_CROSS.sentence, () => expectNone(offences(APPS_SHARE_AND_NEVER_CROSS, files, EXCEPTIONS)))
    it(EVERY_FILE_HAS_A_PLACE.sentence, () => expectNone(offences(EVERY_FILE_HAS_A_PLACE, [files], EXCEPTIONS)))

    const sheets = readTree(['.css'])
    it('reads the style sheets it holds', () => expectFound('.css file', sheets.length))
    it(NO_STYLE_FOR_THE_APP.sentence, () => expectNone(offences(NO_STYLE_FOR_THE_APP, sheets, EXCEPTIONS)))
  })
})
