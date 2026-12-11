// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { afterAll, describe, expect, it } from 'vitest'
import { APP_GUIDES, blocksOf, isSafePath, readGuides, readRepoFile, type Repo } from './guides'
import { LONG_BLOCK_QUOTES_A_FILE, type Guide } from './guides.rules'
import { offences } from './offence'
import { expectFound, expectNone, proveBothWays, type Proof, READS_THE_SOURCE } from './prove'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const TEN = 'one\ntwo\nthree\nfour\nfive\nsix\nseven\neight\nnine\nten\n'
const FILES: Readonly<Record<string, string>> = { 'src/a.ts': TEN }
const standIn: Repo = (path) => FILES[path]

/** A block as a guide writes it: the fences round the lines. */
const block = (language: string, ...lines: string[]): string => ['```' + language, ...lines, '```'].join('\n')
const read = (sample: string): Guide => ({ file: { path: 'docs/sample.md', text: sample }, repo: standIn })
const FIRST_EIGHT = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight']
const NINE_LINES = ['a = 1', 'b = 2', 'c = 3', 'd = 4', 'e = 5', 'f = 6', 'g = 7', 'h = 8', 'i = 9']

const PROOFS: Proof<Guide>[] = [
  {
    rule: LONG_BLOCK_QUOTES_A_FILE,
    kept: `Text\n${block('ts', 'quoted: src/a.ts:1-8', ...FIRST_EIGHT)}`,
    broken: `Text\n${block('ts', 'quoted: src/a.ts:1-8', ...FIRST_EIGHT.slice(0, 3), 'fourth', ...FIRST_EIGHT.slice(4))}`,
    line: 2,
  },
  { rule: LONG_BLOCK_QUOTES_A_FILE, kept: block('ts', ...NINE_LINES.slice(0, 8)), broken: `Text\n\n${block('python', ...NINE_LINES)}`, line: 3 },
  {
    rule: LONG_BLOCK_QUOTES_A_FILE,
    kept: block(
      'sh', '# the checks', 'python3 scripts/check_dashboard.py', 'PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \\', '  discover -s tests',
      'cd practice-web', 'NODE_ENV=test npx vitest run', './pm start', 'git status', 'ls',
    ),
    broken: block('sh', '$ python3 scripts/check_dashboard.py', ...[1, 2, 3, 4, 5, 6, 7, 8].map((number) => `ok  ${number} gate`)),
    line: 1,
  },
  {
    rule: LONG_BLOCK_QUOTES_A_FILE,
    kept: block('ts', 'quoted: src/a.ts:3-4', 'three', 'four'),
    broken: block('ts', 'quoted: src/a.ts:9-12', 'nine', 'ten'),
    line: 1,
  },
  { rule: LONG_BLOCK_QUOTES_A_FILE, kept: block('ts', 'quoted: src/a.ts:10-10', 'ten'), broken: block('ts', 'quoted: src/missing.ts:1-1', 'one'), line: 1 },
  {
    rule: LONG_BLOCK_QUOTES_A_FILE,
    kept: block('ts', 'quoted: src/a.ts:1-2', 'one', 'two'),
    broken: block('ts', 'quoted: src/a.ts:1-3', 'one', 'two'),
    line: 1,
  },
]

const roots: string[] = []

/** A repo's docs written to a folder of their own: each page by its path from the root, which comes back with its closing slash. */
function docsOf(pages: Readonly<Record<string, string>>): string {
  const root = mkdtempSync(join(tmpdir(), 'guides-'))
  roots.push(root)
  for (const [path, text] of Object.entries(pages)) {
    mkdirSync(dirname(join(root, path)), { recursive: true })
    writeFileSync(join(root, path), text)
  }
  return `${root}/`
}

const judged = (root: string): string[] => offences(LONG_BLOCK_QUOTES_A_FILE, readGuides(root).map((file) => ({ file, repo: standIn })), EXCEPTIONS)
const LONG_WITH_NO_QUOTE = `Text\n${block('python', ...NINE_LINES)}\n`

describe('a long code block of a guide quotes a real file', { timeout: READS_THE_SOURCE }, () => {
  afterAll(() => roots.forEach((root) => rmSync(root, { recursive: true, force: true })))

  proveBothWays(PROOFS, read)

  it('proof: a long block with no quote in a page of docs/dashboard/ is found, at that page and the line of its fence', () => {
    const found = judged(docsOf({ 'docs/dashboard/contract.md': LONG_WITH_NO_QUOTE }))
    expect(found).toHaveLength(1)
    expect(found[0]).toContain('docs/dashboard/contract.md:2  ')
  })

  it('proof: the same block in a page of docs/ outside docs/dashboard/ is not judged, and only the pages of docs/dashboard/ are read', () => {
    const root = docsOf({
      'docs/code-patterns.md': LONG_WITH_NO_QUOTE, 'docs/app.md': LONG_WITH_NO_QUOTE, 'docs/engine.md': LONG_WITH_NO_QUOTE,
      'docs/dashboard-notes.md': LONG_WITH_NO_QUOTE, 'docs/dashboard/notes.txt': LONG_WITH_NO_QUOTE, 'docs/dashboard/harness.md': 'No code here.\n',
    })
    expect(readGuides(root).map((file) => file.path)).toEqual(['docs/dashboard/harness.md'])
    expect(judged(root)).toEqual([])
  })

  it('proof: a page in a folder under docs/dashboard/ is read and judged too', () => {
    const found = judged(docsOf({ 'docs/dashboard/more/deeper.md': LONG_WITH_NO_QUOTE }))
    expect(found).toHaveLength(1)
    expect(found[0]).toContain('docs/dashboard/more/deeper.md:2  ')
  })

  it('names the one folder of the app once, and it is the folder the pages of the app lie in', () => {
    expect(APP_GUIDES).toBe('docs/dashboard')
    const pages = [`${APP_GUIDES}/contract.md`, `${APP_GUIDES}/harness.md`, `${APP_GUIDES}/principles.md`]
    expect(readGuides().map((file) => file.path)).toEqual(expect.arrayContaining(pages))
  })

  it('proof: a path in a folder the gate never reads is refused, and the reader is never asked for it', () => {
    const asked: string[] = []
    const spy: Repo = (path) => { asked.push(path); return 'x' }
    const text = block('json', 'quoted: evals/golden/answer.json:1-1', 'x')
    expect(LONG_BLOCK_QUOTES_A_FILE.find({ file: { path: 'docs/sample.md', text }, repo: spy })).toHaveLength(1)
    expect(asked).toEqual([])
  })

  it('proof: only a plain path inside the repo is safe, and none of the folders the gate never reads', () => {
    const never = ['evals/golden/a.json', 'evals/reference/a.json', 'feedback/a.md', 'docs/example-runs/a.md', 'workshop/finished/a.py']
    const sideways = ['Evals/Golden/a.json', '../outside.txt', '/etc/hosts', 'docs/../evals/golden/a.json', 'docs//a.md']
    for (const path of [...never, ...sideways]) {
      expect(isSafePath(path), path).toBe(false)
    }
    for (const path of ['docs/app.md', 'premarket/practice/wall.py', 'tests/test_dashboard_rules.py']) expect(isSafePath(path), path).toBe(true)
  })

  it('proof: the real reader answers nothing for a path it never reads', () => {
    expect(readRepoFile('evals/golden/anything.json')).toBeUndefined()
    expect(readRepoFile('docs/app.md')).toContain('#')
  })

  it('proof: the blocks of a text are found with their fence line and language, and one that never closes runs to the end', () => {
    const found = blocksOf(`Text\n${block('ts', 'a', 'b')}\n\n~~~\nc\n~~~\n${'```'}sh\nd`)
    expect(found).toEqual([{ line: 2, language: 'ts', lines: ['a', 'b'] }, { line: 7, language: '', lines: ['c'] }, { line: 10, language: 'sh', lines: ['d'] }])
  })

  const guides = readGuides()
  it('reads the guides it holds', () => expectFound('guide', guides.length))
  it(LONG_BLOCK_QUOTES_A_FILE.sentence, () => expectNone(offences(LONG_BLOCK_QUOTES_A_FILE, guides.map((file) => ({ file, repo: readRepoFile })), EXCEPTIONS)))
})
