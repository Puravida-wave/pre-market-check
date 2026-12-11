import ts from 'typescript'
import { inFolder, isTestCode } from './source'
import type { Offender, Rule } from '@shared/rules/offence'
import { nodesOf, offenderAt, type Parsed } from '@shared/rules/syntax'

const DEFAULTING = [ts.SyntaxKind.QuestionQuestionToken, ts.SyntaxKind.BarBarToken]
const COMPARING = [
  ts.SyntaxKind.EqualsEqualsToken, ts.SyntaxKind.EqualsEqualsEqualsToken, ts.SyntaxKind.ExclamationEqualsToken, ts.SyntaxKind.ExclamationEqualsEqualsToken,
]
/** The names a constant of nothing is given by: `EMPTY`, `NONE`, `ZERO`, `NO_ROWS`, `DEFAULT_LIMIT`. */
const NAMED_AS_NOTHING = /^(EMPTY|NONE|NOTHING|ZERO|NO_\w+|DEFAULT\w*|FALLBACK\w*)$/

/**
 * What a file counts as a value written in place of a missing one. Words are one only where the server's answer is read:
 * elsewhere "not set" says that it is missing.
 */
interface Stand {
  /** The names of the constants of the file that hold one. */
  constants: Set<string>
  wordsToo: boolean
}

function unwrap(node: ts.Expression): ts.Expression {
  return ts.isParenthesizedExpression(node) || ts.isNonNullExpression(node) ? unwrap(node.expression) : node
}

/** The shapes of nothing: `[]`, `{}`, a number, `''`. A parameter that has one stands in for data that did not come. */
function isNothing(node: ts.Expression): boolean {
  const value = unwrap(node)
  if (ts.isArrayLiteralExpression(value)) return value.elements.length === 0
  if (ts.isObjectLiteralExpression(value)) return value.properties.length === 0
  return ts.isNumericLiteral(value) || (ts.isStringLiteralLike(value) && value.text === '')
}

function isLiteral(node: ts.Expression, wordsToo: boolean): boolean {
  const value = unwrap(node)
  const flag = value.kind === ts.SyntaxKind.TrueKeyword || value.kind === ts.SyntaxKind.FalseKeyword
  return isNothing(value) || flag || (wordsToo && ts.isStringLiteralLike(value))
}

function constantsOf(file: Parsed, wordsToo: boolean): Set<string> {
  const named = nodesOf(file).filter(ts.isVariableDeclaration)
    .filter((node) => node.initializer !== undefined && isLiteral(node.initializer, wordsToo) && (ts.getCombinedNodeFlags(node) & ts.NodeFlags.Const) !== 0)
  return new Set(named.map((node) => node.name.getText()))
}

function isStandIn(node: ts.Expression, stand: Stand): boolean {
  const value = unwrap(node)
  return isLiteral(value, stand.wordsToo) || (ts.isIdentifier(value) && (stand.constants.has(value.text) || NAMED_AS_NOTHING.test(value.text)))
}

function isAbsent(node: ts.Expression): boolean {
  const value = unwrap(node)
  const saysUndefined = (ts.isIdentifier(value) || ts.isStringLiteral(value)) && value.text === 'undefined'
  return value.kind === ts.SyntaxKind.NullKeyword || saysUndefined
}

/** `typeof x` asks about `x`. */
function valueOf(node: ts.Expression): ts.Expression {
  const value = unwrap(node)
  return ts.isTypeOfExpression(value) ? unwrap(value.expression) : value
}

/** The value a condition asks about: `x` in `!x`, `x === undefined` and `x != null`, and in `x` itself when `truthy`; undefined for any other condition. */
function testedBy(condition: ts.Expression, truthy: boolean): ts.Expression | undefined {
  const test = unwrap(condition)
  if (ts.isPrefixUnaryExpression(test) && test.operator === ts.SyntaxKind.ExclamationToken) return unwrap(test.operand)
  if (!ts.isBinaryExpression(test)) return truthy && isChain(test) ? test : undefined
  if (!COMPARING.includes(test.operatorToken.kind)) return undefined
  if (isAbsent(test.right)) return valueOf(test.left)
  return isAbsent(test.left) ? valueOf(test.right) : undefined
}

const plainly = (node: ts.Node): string => node.getText().replace(/\?\./g, '.')

/** A name, or a chain of properties off a name: `rows`, `answer.rows`, `rows.length`. */
function isChain(node: ts.Expression): boolean {
  return ts.isIdentifier(node) || ((ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) && isChain(node.expression))
}

/** `x ? x : []`, `x === undefined ? 0 : x`, `rows ? rows.length : 0`: the value that was asked about, or a stand-in for it. */
function isDefaultTernary(node: ts.ConditionalExpression, stand: Stand): boolean {
  const [standIn, value] = isStandIn(node.whenFalse, stand) ? [node.whenFalse, node.whenTrue] : [node.whenTrue, node.whenFalse]
  const tested = testedBy(node.condition, true)
  if (!isStandIn(standIn, stand) || isStandIn(value, stand) || tested === undefined || !isChain(unwrap(value))) return false
  return plainly(unwrap(value)) === plainly(tested) || plainly(unwrap(value)).startsWith(`${plainly(tested)}.`)
}

function isOperatorDefault(node: ts.BinaryExpression, stand: Stand): boolean {
  return DEFAULTING.includes(node.operatorToken.kind) && isStandIn(node.right, stand)
}

function isParameterDefault(node: ts.Node): boolean {
  return (ts.isParameter(node) || ts.isBindingElement(node)) && node.initializer !== undefined && isNothing(node.initializer)
}

function isWithin(inner: ts.Node, outer: ts.Node): boolean {
  return outer.pos <= inner.pos && inner.end <= outer.end
}

/** A `return` of nothing from a `catch`, or from the branch that says the value is not there: the reader that hides that it could not read. */
function isReturnOfNothing(node: ts.Node): boolean {
  if (!ts.isReturnStatement(node) || node.expression === undefined || !isNothing(node.expression)) return false
  for (let up: ts.Node | undefined = node.parent; up !== undefined; up = up.parent) {
    if (ts.isCatchClause(up)) return true
    if (ts.isIfStatement(up) && testedBy(up.expression, false) !== undefined && isWithin(node, up.thenStatement)) return true
  }
  return false
}

export const NO_DEFAULT_FOR_A_REQUIRED_FIELD: Rule<Parsed> = {
  sentence: 'A missing field is never filled in: no ?? or || with [], {}, 0 or true/false, named or not, and no ternary, parameter default '
    + 'or early return that does the same. Name the reader of an optional field so.',
  find: (file): Offender[] => {
    if (isTestCode(file.path)) return []
    const wordsToo = inFolder(file.path, 'api')
    const stand = { constants: constantsOf(file, wordsToo), wordsToo }
    return nodesOf(file)
      .filter((node) => (ts.isBinaryExpression(node) && isOperatorDefault(node, stand)) || (ts.isConditionalExpression(node) && isDefaultTernary(node, stand))
        || isParameterDefault(node) || isReturnOfNothing(node))
      .map((node) => offenderAt(file, node, node.getText().slice(0, 60)))
  },
}
