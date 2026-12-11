import ts from 'typescript'
import type { Offender, Rule } from '@shared/rules/offence'
import { isFunctionLike, nodesOf, nodesUnder, offenderAt, type Parsed } from '@shared/rules/syntax'
import { functionRunBy, isTestCall, startOf } from './testcalls'

/** A helper that checks something is called by what it does: `expectNone`, `assertShown`. */
const CHECKING_HELPER = /^(expect|assert)[A-Z]\w*$/
/** What `expect.` offers besides a check: nothing in these says that the page did anything. */
const NOT_A_CHECK = [
  'assertions', 'hasAssertions', 'anything', 'any', 'arrayContaining', 'objectContaining', 'stringContaining', 'stringMatching', 'closeTo', 'extend',
]

/** The `expect(...)` a matcher is called on: `expect(a)` in `expect(a).toBe(b)`. */
function expectedIn(expression: ts.Expression): ts.CallExpression | undefined {
  if (ts.isCallExpression(expression) && startOf(expression.expression) === 'expect' && !ts.isPropertyAccessExpression(expression.expression)) return expression
  if (ts.isPropertyAccessExpression(expression) || ts.isCallExpression(expression)) return expectedIn(expression.expression)
  return undefined
}

/** A call that checks what the page did: a matcher on `expect(...)`, `expect.fail`, `assert(...)`, or a helper named `expectX` or `assertX`. */
function isCheck(call: ts.CallExpression): boolean {
  const callee = call.expression
  if (ts.isIdentifier(callee)) return callee.text === 'assert' || CHECKING_HELPER.test(callee.text)
  if (!ts.isPropertyAccessExpression(callee)) return false
  const start = startOf(callee)
  return (start === 'assert' || start === 'expect') && !NOT_A_CHECK.includes(callee.name.text)
}

const LITERAL_KEYWORDS = [ts.SyntaxKind.TrueKeyword, ts.SyntaxKind.FalseKeyword, ts.SyntaxKind.NullKeyword]
const COMPARISONS = ['toBe', 'toEqual', 'toStrictEqual']

/**
 * A value the test itself writes: a literal, a sum or a list of literals, or a `const` of a literal or a sum in the same test. The page did not make it.
 * A `const` list or object is not one: the test may fill it while it runs (`said.push`), and then it holds what the page did.
 */
function isConstant(node: ts.Expression, scope: ts.Node, named = false, depth = 0): boolean {
  if (depth > 8) return false
  const again = (inner: ts.Expression): boolean => isConstant(inner, scope, named, depth + 1)
  if (ts.isParenthesizedExpression(node) || ts.isNonNullExpression(node) || ts.isAsExpression(node)) return again(node.expression)
  if (ts.isPrefixUnaryExpression(node)) return again(node.operand)
  if (ts.isBinaryExpression(node)) return again(node.left) && again(node.right)
  if (ts.isArrayLiteralExpression(node)) return !named && node.elements.every(again)
  if (ts.isObjectLiteralExpression(node)) return !named && node.properties.every((property) => ts.isPropertyAssignment(property) && again(property.initializer))
  if (ts.isIdentifier(node)) return constantsNamed(node.text, scope).some((value) => isConstant(value, scope, true, depth + 1))
  return ts.isLiteralExpression(node) || LITERAL_KEYWORDS.includes(node.kind)
}

/** What `const name = ...` is set to, under this node. */
function constantsNamed(name: string, scope: ts.Node): ts.Expression[] {
  return nodesUnder(scope).filter(ts.isVariableDeclaration)
    .filter((declaration) => declaration.name.getText() === name && (declaration.parent.flags & ts.NodeFlags.Const) !== 0)
    .flatMap((declaration) => (declaration.initializer === undefined ? [] : [declaration.initializer]))
}

/** The `expect(...)` subject of a matcher call and its first argument. */
function subjectAndArgument(call: ts.CallExpression): [ts.Expression, ts.Expression | undefined] | undefined {
  const [subject] = (ts.isPropertyAccessExpression(call.expression) ? expectedIn(call.expression)?.arguments : undefined) ?? []
  return subject === undefined ? undefined : [subject, call.arguments[0]]
}

/** A check that says nothing of the page: of a value the test wrote (`expect(true).toBe(true)`, `const two = 1 + 1; expect(two)`), or of a value
 * against itself. */
function checksNothingOfThePage(call: ts.CallExpression): boolean {
  const found = subjectAndArgument(call)
  if (found === undefined) return false
  const [subject, argument] = found
  const itself = ts.isPropertyAccessExpression(call.expression) && COMPARISONS.includes(call.expression.name.text) && argument?.getText() === subject.getText()
  return itself || isConstant(subject, ts.findAncestor(call, isTestCall) ?? call.getSourceFile())
}

/** The `return` statements of a function that are its own: not those of a function inside it. */
function returnsOf(node: ts.Node): ts.ReturnStatement[] {
  return nodesUnder(node).filter(ts.isReturnStatement).filter((found) => ts.findAncestor(found, (up) => isFunctionLike(up) || up === node) === node)
}

function checksOf(body: ts.Node): ts.CallExpression[] {
  return nodesUnder(body).filter(ts.isCallExpression).filter(isCheck)
}

function helperName(node: ts.Node): string | undefined {
  if (ts.isFunctionDeclaration(node)) return node.name?.text
  return ts.isVariableDeclaration(node) && node.initializer !== undefined && isFunctionLike(node.initializer) ? node.name.getText() : undefined
}

function emptyHelper(file: Parsed, node: ts.Node): Offender[] {
  const name = helperName(node)
  if (name === undefined || !CHECKING_HELPER.test(name)) return []
  return checksOf(node).length > 0 || nodesUnder(node).some(ts.isThrowStatement) ? [] : [offenderAt(file, node, `${name} checks nothing`)]
}

const nameOfTest = (call: ts.CallExpression): string => `${call.expression.getText()}(${call.arguments[0]?.getText().slice(0, 40)})`

/** A test that returns before its first check: the check after the `return` is one the test may never make. */
function returnsEarly(file: Parsed, test: ts.CallExpression): Offender[] {
  const [first] = checksOf(test)
  const callback = functionRunBy(test)
  if (first === undefined || callback === undefined) return []
  return returnsOf(callback).filter((found) => found.getStart(file.tree) < first.getStart(file.tree))
    .map((found) => offenderAt(file, found, `${nameOfTest(test)} returns before its first check`))
}

/** A test with no check, one that returns before it, a check of nothing the page did, and a helper named for checking that checks nothing. */
function emptyChecks(file: Parsed): Offender[] {
  return nodesOf(file).flatMap((node): Offender[] => {
    if (isTestCall(node)) return checksOf(node).length === 0 ? [offenderAt(file, node, `${nameOfTest(node)} checks nothing`)] : returnsEarly(file, node)
    if (ts.isCallExpression(node) && isCheck(node) && checksNothingOfThePage(node)) return [offenderAt(file, node, node.getText().slice(0, 50))]
    return emptyHelper(file, node)
  })
}

export const EVERY_TEST_CHECKS_SOMETHING: Rule<Parsed> = {
  sentence: 'A test checks what the page did: each it() holds an expect(...) with a matcher on something the page did, never on a value the test '
    + 'wrote or on a value against itself, and never after a return; or it calls a helper named expectX or assertX that does.',
  find: emptyChecks,
}
