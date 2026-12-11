import { show } from '@shared/rules/offence'
import type { SourceFile } from '@shared/rules/file'
import { lineAt, parse } from '@shared/rules/syntax'
import { declaredTests } from './testcalls'

/** The part of vitest's JSON report this reads (`--reporter=json --includeTaskLocation`). */
export interface Report {
  numTotalTests: number
  numPendingTests: number
  numTodoTests: number
  testResults: { name: string; assertionResults: { title: string; status: string; location?: { line: number } }[] }[]
}

export const DID_NOT_RUN = 'A test did not run: none is skipped, todo or disabled, so that every test runs.'
export const NOTHING_RAN_FOR_IT = 'A test is declared here and nothing ran for it: a table, a loop or a branch with nothing to run makes no test.'
export const NO_TEST_RAN = 'No test ran.'
export const NO_LOCATIONS = 'The report says no line for a test, so what a file declares cannot be matched to what ran: ask for --includeTaskLocation.'
const RAN = ['passed', 'failed']
const REPORT = '(report)'

type ResultsOfAFile = Report['testResults'][number]

/** The results of a file that are skipped, todo or disabled. */
function switchedOff(results: ResultsOfAFile, path: string): string[] {
  return results.assertionResults.filter(({ status }) => !RAN.includes(status))
    .map((result) => show(DID_NOT_RUN, { path, line: result.location?.line ?? 0, found: `${result.status}: ${result.title}` }))
}

/** The places a file declares a test, with no result inside the call: a result is placed at the line where its `it(...)` was called. */
function declaredWithNoResult(results: ResultsOfAFile, file: SourceFile): string[] {
  const tree = parse(file)
  const ranAt = results.assertionResults.flatMap((result) => (result.location === undefined ? [] : [result.location.line]))
  return declaredTests(tree).flatMap((declared) => {
    const first = lineAt(tree, declared.getStart(tree.tree))
    const last = lineAt(tree, declared.end)
    const found = declared.expression.getText().slice(0, 40)
    return ranAt.some((line) => line >= first && line <= last) ? [] : [show(NOTHING_RAN_FOR_IT, { path: file.path, line: first, found })]
  })
}

/**
 * Every way the report of a run says that a test did not really run, as failure lines. `source` gives a file of the report: its path as a failure
 * shows it, and its text. A test that is skipped, todo or disabled, a place that declares a test and has no result, and a run of nothing, all fail.
 */
export function problemsOf(report: Report, source: (name: string) => SourceFile): string[] {
  if (report.numTotalTests === 0) return [show(NO_TEST_RAN, { path: REPORT, line: 0, found: 'numTotalTests is 0' })]
  const lines = report.testResults.flatMap((results) => {
    const file = source(results.name)
    if (results.assertionResults.some((result) => result.location === undefined)) {
      return [show(NO_LOCATIONS, { path: file.path, line: 0, found: `${results.assertionResults.length} results` })]
    }
    return [...switchedOff(results, file.path), ...declaredWithNoResult(results, file)]
  })
  const counted = report.numPendingTests + report.numTodoTests
  const named = lines.filter((line) => line.includes(DID_NOT_RUN)).length
  return counted > named ? [...lines, show(DID_NOT_RUN, { path: REPORT, line: 0, found: `${counted} counted by the report, ${named} named` })] : lines
}
