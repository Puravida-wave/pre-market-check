import ts from 'typescript'
import type { Rule } from '@shared/rules/offence'
import { commentsOf, nodesOf, offenderAt, type Parsed } from '@shared/rules/syntax'
import { inFolder, isTestCode } from './source'

const SWITCHED_OFF = /@ts-ignore|@ts-expect-error|@ts-nocheck|eslint-disable/

function isCast(node: ts.Node): node is ts.AsExpression | ts.TypeAssertion {
  if (ts.isTypeAssertionExpression(node)) return true
  return ts.isAsExpression(node) && !(ts.isTypeReferenceNode(node.type) && node.type.typeName.getText() === 'const')
}

export const NO_ANY: Rule<Parsed> = {
  sentence: 'No `any`: write the type.',
  find: (file) => nodesOf(file).filter((node) => node.kind === ts.SyntaxKind.AnyKeyword).map((node) => offenderAt(file, node, 'any')),
}

export const NO_CAST: Rule<Parsed> = {
  sentence: 'No `as` cast but `as const`: check the value instead of saying what it is.',
  find: (file) => nodesOf(file).filter(isCast).map((node) => offenderAt(file, node, `as ${node.type.getText()}`)),
}

/** `let late!: string`: a promise to the compiler that the value will be there, as `!` is. */
function isDefiniteAssignment(node: ts.Node): node is ts.VariableDeclaration | ts.PropertyDeclaration {
  return (ts.isVariableDeclaration(node) || ts.isPropertyDeclaration(node)) && node.exclamationToken !== undefined
}

export const NO_NON_NULL: Rule<Parsed> = {
  sentence: 'No non-null `!` and no `late!: string`: handle the value that is not there.',
  find: (file) => [
    ...nodesOf(file).filter(ts.isNonNullExpression).map((node) => offenderAt(file, node, node.getText())),
    ...nodesOf(file).filter(isDefiniteAssignment).map((node) => offenderAt(file, node, node.getText().slice(0, 40))),
  ],
}

/** The names a page reaches the network through besides a bare `fetch`. */
const GLOBALS = ['window', 'globalThis', 'self']

/** `JSON.parse(text)`, or `response.json()`: reading JSON by hand. */
function readsJson(node: ts.Node): boolean {
  if (!ts.isCallExpression(node) || !ts.isPropertyAccessExpression(node.expression)) return false
  const { expression, name } = node.expression
  return (name.text === 'parse' && ts.isIdentifier(expression) && expression.text === 'JSON') || (name.text === 'json' && node.arguments.length === 0)
}

/** `fetch(url)`, `window.fetch(url)` or `new XMLHttpRequest()`: asking the network. */
function callsNetwork(node: ts.Node): boolean {
  if (ts.isNewExpression(node)) return ts.isIdentifier(node.expression) && node.expression.text === 'XMLHttpRequest'
  if (!ts.isCallExpression(node)) return false
  const callee = node.expression
  if (ts.isIdentifier(callee)) return callee.text === 'fetch'
  return ts.isPropertyAccessExpression(callee) && callee.name.text === 'fetch' && ts.isIdentifier(callee.expression) && GLOBALS.includes(callee.expression.text)
}

export const NO_JSON_OUTSIDE_THE_API: Rule<Parsed> = {
  sentence: 'Only api/ calls the network or parses JSON: no fetch, no XMLHttpRequest, no JSON.parse and no .json() elsewhere in the code of the page.',
  find: (file) => {
    if (inFolder(file.path, 'api') || isTestCode(file.path)) return []
    return nodesOf(file).filter((node) => readsJson(node) || callsNetwork(node)).map((node) => offenderAt(file, node, node.getText().slice(0, 40)))
  },
}

export const NO_SWITCHED_OFF_CHECK: Rule<Parsed> = {
  sentence: 'No switched-off check: no @ts-ignore, @ts-expect-error, @ts-nocheck or eslint-disable.',
  find: (file) => commentsOf(file).filter((comment) => SWITCHED_OFF.test(comment.text))
    .map((comment) => ({ path: file.path, line: comment.line, found: comment.text.trim() })),
}

export const TYPE_RULES = [NO_ANY, NO_CAST, NO_NON_NULL, NO_SWITCHED_OFF_CHECK, NO_JSON_OUTSIDE_THE_API]
