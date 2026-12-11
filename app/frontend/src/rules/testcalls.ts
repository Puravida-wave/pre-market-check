import ts from 'typescript'
import { isFunctionLike, nodesOf, type Parsed } from '@shared/rules/syntax'

export const SUITE_NAMES = ['it', 'test', 'describe', 'suite']

/** The name at the start of `it.concurrent.only`: `it`. */
export function rootName(expression: ts.Expression): string {
  return ts.isPropertyAccessExpression(expression) ? rootName(expression.expression) : expression.getText()
}

/** The name at the start of a chain of calls and properties: `expect` in `expect(a).not.toBe(b)`. */
export function startOf(expression: ts.Expression): string {
  if (ts.isPropertyAccessExpression(expression) || ts.isCallExpression(expression) || ts.isNonNullExpression(expression)) return startOf(expression.expression)
  return ts.isIdentifier(expression) ? expression.text : ''
}

/** The function a test call runs: `fn` in `it('a', fn)`. */
export function functionRunBy(call: ts.CallExpression): ts.FunctionLikeDeclaration | undefined {
  for (const argument of call.arguments) {
    if (isFunctionLike(argument)) return argument
  }
  return undefined
}

/**
 * The callback a test or a suite is written in: `it('says', () => {})`, and the same with a table, `describe.each(rows)('says', (row) => {})` or
 * `it.each(rows)('says', (row) => {})`, or a modifier, `it.only('says', () => {})`.
 */
export function callbackOf(fn: ts.Node, names: readonly string[]): boolean {
  const call = fn.parent
  return ts.isCallExpression(call) && names.includes(startOf(call.expression)) && call.arguments.some((argument) => argument === fn)
}

export function isTestCall(node: ts.Node): node is ts.CallExpression {
  return ts.isCallExpression(node) && ['it', 'test'].includes(startOf(node.expression)) && node.arguments.some(isFunctionLike)
}

/** Every place a file declares a test: `it('a', fn)`, `test('a', fn)`, `it.each(rows)('a', fn)`. */
export function declaredTests(file: Parsed): ts.CallExpression[] {
  return nodesOf(file).filter(isTestCall)
}
