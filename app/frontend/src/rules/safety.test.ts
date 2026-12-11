// @vitest-environment node
import { describe, it } from 'vitest'
import { offences } from '@shared/rules/offence'
import { expectFound, expectNone, proofOf, proveBothWays, type Proof, READS_THE_SOURCE } from '@shared/rules/prove'
import { NO_CONSOLE, NO_RAW_HTML, NO_TEXT_AS_CODE, NOTHING_FROM_ANOTHER_HOST, NOTHING_STORED, SAFETY_RULES } from './safety.rules'
import { parseOne } from '@shared/rules/samples'
import { readSources } from './source'
import { parse, type Parsed } from '@shared/rules/syntax'

// Files that may break a rule, each as "path: reason". Empty on purpose: fix the code, or ask for the rule to change (docs/dashboard/harness.md).
const EXCEPTIONS: readonly string[] = []

const PROOFS: Proof<Parsed>[] = [
  { rule: NO_RAW_HTML, kept: 'export const a = <p>{text}</p>', broken: 'export const a = <p dangerouslySetInnerHTML={{ __html: text }} />', line: 1 },
  { rule: NO_RAW_HTML, kept: 'export const a = "innerHTML is only a word here"', broken: 'const ok = 1\nel.innerHTML = text', line: 2 },
  { rule: NO_RAW_HTML, kept: 'export const a = 1', broken: 'el.outerHTML = text', line: 1 },
  { rule: NO_RAW_HTML, kept: 'export const a = <p>{text}</p>', broken: "el.insertAdjacentHTML('beforeend', text)", line: 1 },
  { rule: NO_RAW_HTML, kept: 'export const a = document.title', broken: 'document.write(text)', line: 1 },
  { rule: NO_RAW_HTML, kept: 'export const a = <iframe src="/x" />', broken: 'export const a = <iframe srcDoc={text} />', line: 1 },
  { rule: NO_TEXT_AS_CODE, kept: 'export const a = JSON.parse(text)', broken: 'export const a = eval(text)', line: 1 },
  { rule: NO_TEXT_AS_CODE, kept: 'export const a = new Date()', broken: 'export const a = new Function("return 1")', line: 1 },
  { rule: NO_TEXT_AS_CODE, kept: 'export const a = fn.call(window)', broken: 'export const a = window.Function(text)', line: 1 },
  { rule: NO_TEXT_AS_CODE, kept: 'export const a = Math.max(1, 2)', broken: "export const a = globalThis['Function'](text)", line: 1 },
  { rule: NO_CONSOLE, kept: 'export const a = log.info("x")', broken: 'const ok = 1\nconsole.error(ok)', line: 2 },
  { rule: NO_CONSOLE, kept: 'export const a = log.info("x")', broken: 'const { warn } = console', line: 1 },
  { rule: NO_CONSOLE, kept: 'export const a = 1', broken: 'const ok = 1\ndebugger', line: 2 },
  { rule: NOTHING_STORED, kept: 'export const a = document.title', broken: 'const ok = 1\nwindow.localStorage.setItem("a", ok)', line: 2 },
  { rule: NOTHING_STORED, kept: 'export const a = 1', broken: 'sessionStorage.clear()', line: 1 },
  { rule: NOTHING_STORED, kept: "window['scrollTo'](0, 0)", broken: "window['localStorage'].clear()", line: 1 },
  { rule: NOTHING_STORED, kept: 'export const a = config[name]', broken: "window['local' + 'Storage'].clear()", line: 1 },
  { rule: NOTHING_STORED, kept: 'export const a = 1', broken: "indexedDB.open('a')", line: 1 },
  { rule: NOTHING_STORED, kept: 'export const a = 1', broken: "caches.open('a')", line: 1 },
  { rule: NOTHING_STORED, kept: 'export const a = document.title', broken: 'document.cookie = "a=1"', line: 1 },
  {
    rule: NOTHING_FROM_ANOTHER_HOST,
    kept: 'export const a = "/api/meta"\nexport const b = "see http://x in a sentence"',
    broken: 'export const a = "https://example.com/x"',
    line: 1,
  },
  { rule: NOTHING_FROM_ANOTHER_HOST, kept: 'export const a = `${base}/api`', broken: 'export const a = `http://${host}/api`', line: 1 },
  {
    rule: NOTHING_FROM_ANOTHER_HOST,
    kept: 'export const a = <a href="#/logs">Logs</a>',
    broken: 'export const a = <a href="https://example.com">Logs</a>',
    line: 1,
  },
  {
    rule: NOTHING_FROM_ANOTHER_HOST,
    kept: 'export const a = "http://127.0.0.1:8800/api"\nexport const b = `http://127.0.0.1:${port}`',
    broken: 'export const a = "http://127.0.0.1.example.com/x"',
    line: 1,
  },
  { rule: NOTHING_FROM_ANOTHER_HOST, kept: 'export const a = "http://localhost:8800"', broken: 'export const a = "//example.com/x"', line: 1 },
  { rule: NOTHING_FROM_ANOTHER_HOST, kept: 'export const a = "/api/meta"', broken: 'export const a = "wss://example.com/x"', line: 1 },
  { rule: NOTHING_FROM_ANOTHER_HOST, kept: 'export const a = fetch("/api/meta")', broken: 'export const a = new WebSocket(url)', line: 1 },
]

// A test is code that a desk will copy: it keeps the rules of safety as the page does.
const TESTS_KEEP_THEM_TOO: Proof<Parsed>[] = [
  proofOf(NOTHING_FROM_ANOTHER_HOST)(
    '//// lib/days.test.ts\nexport const a = "http://127.0.0.1:8800"', '//// lib/days.test.ts\nexport const a = "http://example.com/x"',
  ),
  proofOf(NOTHING_STORED)('//// app/layout/bar.test.tsx\nexport const a = 1', '//// app/layout/bar.test.tsx\nlocalStorage.clear()'),
  proofOf(NO_CONSOLE)('//// app/layout/bar.test.tsx\nexport const a = 1', '//// test/a.ts\nconsole.log(1)'),
]

describe('the page is safe to read what the agent wrote', { timeout: READS_THE_SOURCE }, () => {
  proveBothWays([...PROOFS, ...TESTS_KEEP_THEM_TOO], parseOne)

  const files = readSources(['.ts', '.tsx']).map(parse)
  it('reads the source it holds', () => expectFound('.ts or .tsx file', files.length))
  for (const rule of SAFETY_RULES) {
    it(rule.sentence, () => expectNone(offences(rule, files, EXCEPTIONS)))
  }
})
