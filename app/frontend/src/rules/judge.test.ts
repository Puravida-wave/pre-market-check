// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { show } from '@shared/rules/offence'
import { IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY } from './boundaries.rules'
import { EVERY_TEST_CHECKS_SOMETHING } from './checks.rules'
import { A_JSON_FILE_IS_JSON, EVERY_FILE_IS_READ } from './files.rules'
import { judgeFile } from './judge'
import { NO_SUM } from './numbers.rules'
import { GENERATED_FILES } from './source'
import { ONE_COMPONENT } from './structure.rules'
import { TOKENS_SHEET } from './styles.rules'

const SUM = 'export const a = (n: number, m: number) => n - m\n'
const TWO_COMPONENTS = 'export function A() {\n  return <p>a</p>\n}\nexport function B() {\n  return <p>b</p>\n}\n'
const EMPTY_TEST = "it('says', () => {\n  run()\n})\n"

const sentences = (path: string, text: string): string[] => judgeFile({ path, text }).map((line) => line.split('  ')[1] ?? '')

describe('one file is judged by the rules of its kind', () => {
  it('names the path, the line, the rule and what was found, as a failure of the tests does', () => {
    const found = judgeFile({ path: 'lib/gap.ts', text: SUM })
    expect(found).toEqual([show(NO_SUM.sentence, { path: 'lib/gap.ts', line: 1, found: 'n - m' })])
  })

  it('finds nothing in a file that keeps the rules', () => {
    expect(judgeFile({ path: 'lib/gap.ts', text: 'export const a = (rows: string[]) => rows.length\n' })).toEqual([])
  })

  it('holds a file that draws a screen to the rules of components, and a helper of tests to none of them', () => {
    expect(sentences('features/markets/Both.tsx', TWO_COMPONENTS)).toEqual([ONE_COMPONENT.sentence])
    expect(sentences('test/both.tsx', TWO_COMPONENTS)).toEqual([])
  })

  it('holds a test to the rules of tests, and the page to none of them', () => {
    expect(sentences('lib/gap.test.ts', EMPTY_TEST)).toEqual([EVERY_TEST_CHECKS_SOMETHING.sentence])
    expect(sentences('lib/gap.ts', EMPTY_TEST)).toEqual([])
  })

  it('holds a file to the rule of the imports that leave src, and an import by an alias to none', () => {
    expect(sentences('lib/a.ts', "import { a } from '../../../practice-web/src/shared/lib/a'\n")).toEqual([IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY.sentence])
    expect(sentences('lib/a.ts', "import { a } from '@shared/lib/a'\n")).toEqual([])
  })

  it('reads a style sheet with the rules of the look, and a file of an ending no rule reads with the rule of endings alone', () => {
    expect(sentences('styles/a.css', 'a { border: 1px solid red; }\n')).toHaveLength(1)
    expect(sentences('README.md', SUM)).toEqual([EVERY_FILE_IS_READ.sentence])
  })

  it('reads a .json file as JSON', () => {
    expect(judgeFile({ path: 'contract/a.json', text: '{ "a": 1 }' })).toEqual([])
    expect(sentences('contract/a.json', '{ "a": ')).toEqual([A_JSON_FILE_IS_JSON.sentence])
  })

  it.each(GENERATED_FILES)('says nothing of %s, which a tool writes, and the same text in a file written by hand is judged', (path) => {
    expect(judgeFile({ path, text: SUM })).toEqual([])
    expect(judgeFile({ path: `${path}.by-hand.ts`, text: SUM })).toHaveLength(1)
  })

  it('reads the sheet of tokens by no rule of the look, which is where colours are written, and any other sheet by all of them', () => {
    expect(sentences(TOKENS_SHEET, ':root[data-app="desk"] { --page: #f5f5f3 }\n')).toEqual([])
    expect(sentences('styles/a.css', ':root[data-app="desk"] { --page: #f5f5f3 }\n')).toHaveLength(1)
  })

  it('knows a token of the shared sheet and one of the App own sheet, and no other', () => {
    expect(sentences('styles/a.css', 'a { color: var(--focus); background: var(--desk-line); }\n')).toEqual([])
    expect(sentences('styles/a.css', 'a { color: var(--nobody-defines-this); }\n')).toHaveLength(1)
  })
})
