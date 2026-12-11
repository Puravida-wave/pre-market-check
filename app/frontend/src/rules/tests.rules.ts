import ts from 'typescript'
import type { Offender, Rule } from '@shared/rules/offence'
import { nodesOf, nodesUnder, offenderAt, type Parsed } from '@shared/rules/syntax'
import { EVERY_TEST_CHECKS_SOMETHING } from './checks.rules'
import { functionRunBy, isTestCall, rootName, startOf, SUITE_NAMES } from './testcalls'

const SWITCHED_OFF = ['only', 'skip', 'skipIf', 'runIf', 'todo', 'fails']
/** The names a test file takes from the runner. Under another name no rule here would know the call for a test. */
const RUNNER_NAMES = [...SUITE_NAMES, 'expect']
const TABLES = ['each', 'for']
const OLD_SKIPS = ['xit', 'xtest', 'xdescribe', 'fit', 'fdescribe']
const SNAPSHOTS = ['toMatchSnapshot', 'toMatchInlineSnapshot', 'toMatchFileSnapshot', 'toThrowErrorMatchingSnapshot', 'toThrowErrorMatchingInlineSnapshot']

function propertyNamed(file: Parsed, names: readonly string[], onlyOn?: readonly string[]): Offender[] {
  return nodesOf(file).filter(ts.isPropertyAccessExpression)
    .filter((node) => names.includes(node.name.text) && (onlyOn === undefined || onlyOn.includes(rootName(node.expression))))
    .map((node) => offenderAt(file, node, node.getText()))
}

/** `it('a', { skip: true }, fn)`: a switch in the options of a test or a suite. */
function optionsThatSwitchOff(file: Parsed): Offender[] {
  return nodesOf(file).filter(ts.isCallExpression).filter((call) => SUITE_NAMES.includes(startOf(call.expression)))
    .flatMap((call) => call.arguments.filter(ts.isObjectLiteralExpression))
    .flatMap((options) => options.properties.filter((property) => property.name !== undefined && SWITCHED_OFF.includes(property.name.getText())))
    .map((property) => offenderAt(file, property, property.getText()))
}

/** `it('a', (context) => { context.skip() })` and `it('a', ({ skip }) => ...)`: the skip the runner hands to the test. */
function skipsFromInside(file: Parsed): Offender[] {
  return nodesOf(file).filter(isTestCall).flatMap((call) => {
    const [first] = functionRunBy(call)?.parameters ?? []
    if (first === undefined) return []
    if (ts.isObjectBindingPattern(first.name)) {
      return first.name.elements.filter((element) => (element.propertyName ?? element.name).getText() === 'skip')
        .map((element) => offenderAt(file, element, 'skip'))
    }
    return nodesUnder(call).filter(ts.isPropertyAccessExpression)
      .filter((access) => access.expression.getText() === first.name.getText() && access.name.text === 'skip')
      .map((access) => offenderAt(file, access, access.getText()))
  })
}

/** `import { it as spec }` and `const spec = it`: a test under another name, where no rule here would know it for a test. */
function renamedRunnerNames(file: Parsed): Offender[] {
  const imported = nodesOf(file).filter(ts.isImportSpecifier).filter((node) => node.propertyName !== undefined && RUNNER_NAMES.includes(node.propertyName.text))
  const copied = nodesOf(file).filter(ts.isVariableDeclaration)
    .filter((node) => node.initializer !== undefined && ts.isIdentifier(node.initializer) && RUNNER_NAMES.includes(node.initializer.text))
  return [...imported, ...copied].map((node) => offenderAt(file, node, node.getText()))
}

/** `it.each([])('a', fn)`: a table with nothing in it declares a test that never exists. */
function emptyTables(file: Parsed): Offender[] {
  return nodesOf(file).filter(ts.isCallExpression)
    .filter((call) => ts.isPropertyAccessExpression(call.expression) && TABLES.includes(call.expression.name.text))
    .filter((call) => SUITE_NAMES.includes(rootName(call.expression)))
    .filter((call) => {
      const [table] = call.arguments
      return table !== undefined && ts.isArrayLiteralExpression(table) && table.elements.length === 0
    })
    .map((call) => offenderAt(file, call, call.getText()))
}

export const NO_ONLY_NO_SKIP: Rule<Parsed> = {
  sentence: 'No test switched off or left out: no .only, .skip, .skipIf, .runIf, .todo or .fails, no skip option, no context.skip(), '
    + 'no it.each over nothing, and no it, test, describe or expect under another name.',
  find: (file) => [
    ...propertyNamed(file, SWITCHED_OFF, SUITE_NAMES),
    ...nodesOf(file).filter(ts.isIdentifier).filter((node) => OLD_SKIPS.includes(node.text)).map((node) => offenderAt(file, node, node.text)),
    ...optionsThatSwitchOff(file),
    ...skipsFromInside(file),
    ...renamedRunnerNames(file),
    ...emptyTables(file),
  ],
}

export const NO_SNAPSHOT: Rule<Parsed> = {
  sentence: 'No snapshot: say in words what the screen must show.',
  find: (file) => [
    ...propertyNamed(file, SNAPSHOTS),
    ...nodesOf(file).filter(ts.isIdentifier).filter((node) => SNAPSHOTS.includes(node.text)).map((node) => offenderAt(file, node, node.text)),
  ],
}

/** `setTimeout`, and `globalThis['setTimeout']`: the name as a word, and as a string between brackets. */
const namesSetTimeout = (node: ts.Node): boolean =>
  (ts.isIdentifier(node) || (ts.isStringLiteralLike(node) && ts.isElementAccessExpression(node.parent))) && node.text === 'setTimeout'

/** The one file that may name `setTimeout`: the fake server holds an answer back for as long as a test asks (`delayMs`). Exact path; no other file. */
export const THE_FAKE_SERVER = 'test/fakeServer.ts'

export const NO_WAITING_BY_TIMEOUT: Rule<Parsed> = {
  sentence: `No setTimeout in a test, except in ${THE_FAKE_SERVER}: wait for what you expect with waitFor or findBy, or use fake timers.`,
  find: (file) => {
    if (file.path === THE_FAKE_SERVER) return []
    return nodesOf(file).filter(namesSetTimeout).map((node) => offenderAt(file, node, node.parent.getText().slice(0, 50)))
  },
}

export const TEST_RULES = [NO_ONLY_NO_SKIP, NO_SNAPSHOT, NO_WAITING_BY_TIMEOUT, EVERY_TEST_CHECKS_SOMETHING]
