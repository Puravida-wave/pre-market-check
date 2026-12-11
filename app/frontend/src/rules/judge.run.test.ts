// @vitest-environment node
import { spawn, spawnSync } from 'node:child_process'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { show } from '@shared/rules/offence'
import { NO_SUM } from './numbers.rules'
import { NO_TEST_RAN } from './ran'

const FRONTEND = fileURLToPath(new URL('../../', import.meta.url))

/** What the loader answers when its stdin is written in pieces of `size` characters, each after the one before was written, as Python's subprocess does. */
async function answerToPieces(input: string, size: number): Promise<{ status: number | null; stdout: string; stderr: string }> {
  const child = spawn(process.execPath, ['scripts/judge.run.mjs', '--report'], { cwd: FRONTEND })
  const said = { stdout: '', stderr: '' }
  child.stdout.on('data', (chunk: Buffer) => { said.stdout += chunk.toString() })
  child.stderr.on('data', (chunk: Buffer) => { said.stderr += chunk.toString() })
  const closed = once(child, 'close')
  for (let at = 0; at < input.length; at += size) {
    await new Promise((written) => child.stdin.write(input.slice(at, at + size), written))
  }
  child.stdin.end()
  const [status = null]: (number | null)[] = await closed
  return { status, ...said }
}

describe('the loader the quality hook runs judges one file outside the test runner', () => {
  it('answers one JSON array of failure lines for the text on stdin, named from src', () => {
    const loaded = spawnSync(process.execPath, ['scripts/judge.run.mjs', 'lib/gap.ts'], {
      cwd: FRONTEND,
      input: 'export const a = (n: number, m: number) => n - m\n',
      encoding: 'utf8',
    })
    expect(loaded.status, loaded.stderr).toBe(0)
    expect(JSON.parse(loaded.stdout)).toEqual([show(NO_SUM.sentence, { path: 'lib/gap.ts', line: 1, found: 'n - m' })])
  }, 30_000)

  it('answers the failure lines of a vitest report on stdin when asked for --report', () => {
    const report = { numTotalTests: 0, numPendingTests: 0, numTodoTests: 0, testResults: [] }
    const input = JSON.stringify(report)
    const loaded = spawnSync(process.execPath, ['scripts/judge.run.mjs', '--report'], { cwd: FRONTEND, input, encoding: 'utf8' })
    expect(loaded.status, loaded.stderr).toBe(0)
    expect(JSON.parse(loaded.stdout)).toEqual([show(NO_TEST_RAN, { path: '(report)', line: 0, found: 'numTotalTests is 0' })])
  }, 30_000)

  it('reads a report that reaches it in pieces, after it has started: the gates send a whole run of tests that way', async () => {
    const results = Array.from({ length: 1500 }, (_, index) => ({ title: `t${index}`, status: 'passed', location: { line: 1 } }))
    const file = { name: `${FRONTEND}src/rules/source.ts`, assertionResults: results }
    const report = { numTotalTests: results.length, numPendingTests: 0, numTodoTests: 0, testResults: [file] }
    const loaded = await answerToPieces(JSON.stringify(report), 512)
    expect(loaded.stderr).toBe('')
    expect(loaded.status).toBe(0)
    expect(JSON.parse(loaded.stdout)).toEqual([])
  }, 60_000)
})
