// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { show } from '@shared/rules/offence'
import { DID_NOT_RUN, NO_LOCATIONS, NO_TEST_RAN, NOTHING_RAN_FOR_IT, problemsOf, type Report } from './ran'

// A file that declares a test on line 2 and a table of two on line 3, and the report of a run of it.
const FILE = "import { it } from 'vitest'\nit('a', () => {})\nit.each([1, 2])('b %s', () => {})\n"
const PATH = 'lib/a.test.ts'

const at = (title: string, status: string, line: number) => ({ title, status, location: { line } })
const REPORT: Report = {
  numTotalTests: 3,
  numPendingTests: 0,
  numTodoTests: 0,
  testResults: [{ name: '/web/lib/a.test.ts', assertionResults: [at('a', 'passed', 2), at('b 1', 'passed', 3), at('b 2', 'passed', 3)] }],
}
const results = (...changed: ReturnType<typeof at>[]): Report => ({ ...REPORT, testResults: [{ name: '/web/lib/a.test.ts', assertionResults: changed }] })
const problems = (report: Report): string[] => problemsOf(report, () => ({ path: PATH, text: FILE }))

describe('the report of a run says which tests did not run', () => {
  it('has nothing to say of a run in which every test that is declared ran', () => {
    expect(problems(REPORT)).toEqual([])
  })

  it('names a test that is skipped, and one that is todo, by file, line and title', () => {
    const skipped = problems(results(at('a', 'skipped', 2), at('b 1', 'passed', 3)))
    const todo = problems(results(at('a', 'passed', 2), at('b 1', 'todo', 3)))
    expect(skipped).toEqual([show(DID_NOT_RUN, { path: PATH, line: 2, found: 'skipped: a' })])
    expect(todo).toEqual([show(DID_NOT_RUN, { path: PATH, line: 3, found: 'todo: b 1' })])
  })

  it('names a place that declares a test and has no result: a table with nothing in it', () => {
    const found = problems(results(at('a', 'passed', 2)))
    expect(found).toEqual([show(NOTHING_RAN_FOR_IT, { path: PATH, line: 3, found: 'it.each([1, 2])' })])
  })

  it('takes every row of a table to be the one test it was declared as', () => {
    expect(problems(results(at('a', 'passed', 2), at('b 1', 'passed', 3)))).toEqual([])
  })

  it('fails a run in which no test ran, and a report that does not say where its tests are', () => {
    expect(problems({ ...REPORT, numTotalTests: 0, testResults: [] })).toEqual([show(NO_TEST_RAN, { path: '(report)', line: 0, found: 'numTotalTests is 0' })])
    const unplaced = { title: 'a', status: 'passed' }
    expect(problems({ ...REPORT, testResults: [{ name: '/web/lib/a.test.ts', assertionResults: [unplaced] }] }))
      .toEqual([show(NO_LOCATIONS, { path: PATH, line: 0, found: '1 results' })])
  })

  it('fails a count of tests that did not run that no result names', () => {
    const counted = problems({ ...REPORT, numPendingTests: 1 })
    expect(counted).toEqual([show(DID_NOT_RUN, { path: '(report)', line: 0, found: '1 counted by the report, 0 named' })])
  })
})
