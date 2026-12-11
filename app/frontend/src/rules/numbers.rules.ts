import ts from 'typescript'
import { importsOf } from './modules'
import type { Offender, Rule } from '@shared/rules/offence'
import { isTestCode } from './source'
import { nodesOf, offenderAt, type Parsed } from '@shared/rules/syntax'

const { SyntaxKind } = ts

// What the page may do with a number: print it as it came, and count the rows it shows with `.length`. Everything else is the server's work.

/** The signs that work a number out. `+` is not here: it also joins words, so it has its own test below. */
const SUMS = [
  SyntaxKind.MinusToken, SyntaxKind.AsteriskToken, SyntaxKind.AsteriskAsteriskToken, SyntaxKind.SlashToken, SyntaxKind.PercentToken,
  SyntaxKind.MinusEqualsToken, SyntaxKind.AsteriskEqualsToken, SyntaxKind.AsteriskAsteriskEqualsToken, SyntaxKind.SlashEqualsToken,
  SyntaxKind.PercentEqualsToken,
  SyntaxKind.BarToken, SyntaxKind.AmpersandToken, SyntaxKind.CaretToken, SyntaxKind.LessThanLessThanToken, SyntaxKind.GreaterThanGreaterThanToken,
  SyntaxKind.GreaterThanGreaterThanGreaterThanToken, SyntaxKind.BarEqualsToken, SyntaxKind.AmpersandEqualsToken, SyntaxKind.CaretEqualsToken,
]
const STEPS = [SyntaxKind.PlusPlusToken, SyntaxKind.MinusMinusToken]
const NUMBER_CALLS = ['Number', 'parseInt', 'parseFloat', 'BigInt', 'Number.parseInt', 'Number.parseFloat', 'Intl.NumberFormat']
const NUMBER_METHODS = ['toFixed', 'toPrecision', 'toExponential', 'toLocaleString']
/** The methods that give text back, so that `+` after one of them joins words. */
const TEXT_METHODS = ['toUpperCase', 'toLowerCase', 'trim', 'join', 'charAt', 'padStart', 'padEnd', 'repeat', 'toString', 'replace', 'substring']

/**
 * What the workshop's `lib/format` holds that makes words or shows a moment. The rest of it (`num`, `bigNumbers`, `durationText`) rounds, regroups or adds up,
 * so a new helper there is not the page's until a person puts its name here.
 */
export const TEXT_HELPERS = [
  'parseUtc', 'timeUtc', 'dateUtc', 'formatUtc', 'longDate', 'shortSha', 'firstSentence', 'plural', 'joinNatural', 'capital',
  'roleWords', 'decidedBy', 'atStory', 'actorLabel', 'isStopCheck', 'isBlocked', 'isHeld',
]

function givesText(call: ts.CallExpression): boolean {
  const callee = call.expression
  return callee.getText() === 'String' || (ts.isPropertyAccessExpression(callee) && TEXT_METHODS.includes(callee.name.text))
}

/** Text, so that `+` joins it: a string, a template, `String(x)`, a text method, or a join that already holds one. */
function isText(node: ts.Expression): boolean {
  if (ts.isParenthesizedExpression(node)) return isText(node.expression)
  if (ts.isStringLiteralLike(node) || ts.isTemplateExpression(node)) return true
  if (ts.isCallExpression(node)) return givesText(node)
  return ts.isBinaryExpression(node) && node.operatorToken.kind === SyntaxKind.PlusToken && (isText(node.left) || isText(node.right))
}

function isSumOfBinary(node: ts.BinaryExpression): boolean {
  const kind = node.operatorToken.kind
  if (SUMS.includes(kind)) return true
  if (kind === SyntaxKind.PlusToken) return !isText(node.left) && !isText(node.right)
  return kind === SyntaxKind.PlusEqualsToken && !isText(node.right)
}

/** A sign that works on a value: `+x` makes a number of it, `-x` turns it round, `x++` adds one. `-1`, a number written out, is not work. */
function isSumOfUnary(node: ts.Node): boolean {
  if (ts.isPostfixUnaryExpression(node)) return STEPS.includes(node.operator)
  if (!ts.isPrefixUnaryExpression(node)) return false
  const sign = node.operator === SyntaxKind.MinusToken || node.operator === SyntaxKind.PlusToken
  if (sign) return !ts.isNumericLiteral(node.operand)
  return STEPS.includes(node.operator) || node.operator === SyntaxKind.TildeToken
}

function isMath(node: ts.Node): boolean {
  return ts.isPropertyAccessExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 'Math'
}

function isNumberCall(node: ts.Node): boolean {
  if (!ts.isCallExpression(node) && !ts.isNewExpression(node)) return false
  const method = ts.isPropertyAccessExpression(node.expression) ? node.expression.name.text : ''
  return NUMBER_CALLS.includes(node.expression.getText()) || NUMBER_METHODS.includes(method)
}

function inThePage(file: Parsed): boolean {
  return !isTestCode(file.path)
}

function found(file: Parsed, keep: (node: ts.Node) => boolean): Offender[] {
  return inThePage(file) ? nodesOf(file).filter(keep).map((node) => offenderAt(file, node, node.getText().slice(0, 50))) : []
}

/** The one module of the page that steps a name by one. */
const STEPPING_MODULE = 'lib/counting.ts'

/** `place + 1` or `count - 1`: a name moved one place along, and nothing else (not another number, not two names, not a product). */
function isOneStep(node: ts.Node): boolean {
  if (!ts.isBinaryExpression(node)) return false
  const kind = node.operatorToken.kind
  const steps = kind === SyntaxKind.PlusToken || kind === SyntaxKind.MinusToken
  return steps && ts.isIdentifier(node.left) && ts.isNumericLiteral(node.right) && node.right.text === '1'
}

function isWork(node: ts.Node): boolean {
  return (ts.isBinaryExpression(node) && isSumOfBinary(node)) || isSumOfUnary(node)
}

export const NO_SUM: Rule<Parsed> = {
  sentence: 'The page works out no number: no difference, sum, product, ratio or remainder. '
    + 'It counts the rows it shows with .length and joins words with a template string. '
    + `Only ${STEPPING_MODULE} steps a name by one, as name + 1 or name - 1: those are places in a list the page shows and counters of its own requests, `
    + "never a figure of the desk's.",
  find: (file) => found(file, (node) => isWork(node) && !(file.path === STEPPING_MODULE && isOneStep(node))),
}

export const NO_NUMBER_FUNCTION: Rule<Parsed> = {
  sentence: 'The page works out no number: no Math, Number(), parseInt, parseFloat, toFixed or toLocaleString. It prints what the server sent.',
  find: (file) => found(file, (node) => isMath(node) || isNumberCall(node)),
}

/** The workshop's `lib/format`, which the page imports through the alias `@shared`: this app has no `lib/format` of its own. */
const FORMAT_MODULE = '@shared/lib/format'

function unlistedHelpers(file: Parsed): Offender[] {
  return importsOf(file).filter((entry) => entry.specifier === FORMAT_MODULE).flatMap((entry) => {
    const named = entry.names.length > 0 ? entry.names : ['everything']
    const others = named.filter((name) => !TEXT_HELPERS.includes(name))
    return others.map((name) => ({ path: file.path, line: entry.line, found: `imports ${name} from ${entry.specifier}` }))
  })
}

export const ONLY_TEXT_HELPERS_FROM_FORMAT: Rule<Parsed> = {
  sentence: `The page takes from lib/format only helpers that make words or show a moment (${TEXT_HELPERS.join(', ')}): the others round, regroup or add up.`,
  find: (file) => (inThePage(file) ? unlistedHelpers(file) : []),
}

function isReplaceOverDigits(node: ts.Node): boolean {
  if (!ts.isCallExpression(node) || !ts.isPropertyAccessExpression(node.expression)) return false
  const over = node.arguments[0]
  const replaces = ['replace', 'replaceAll'].includes(node.expression.name.text)
  return replaces && over !== undefined && ts.isRegularExpressionLiteral(over) && /\\d|\[0-9]/.test(over.text)
}

export const NO_REGROUPED_DIGITS: Rule<Parsed> = {
  sentence: 'The page never regroups the digits of a number inside a sentence: no replace over digits, because an order id is not a figure.',
  find: (file) => found(file, isReplaceOverDigits),
}

export const NUMBER_RULES = [NO_SUM, NO_NUMBER_FUNCTION, ONLY_TEXT_HELPERS_FROM_FORMAT, NO_REGROUPED_DIGITS]
