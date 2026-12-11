import ts from 'typescript'
import { isFunctionLike, isJsx, leavesOf, lineAt, nodesOf, nodesUnder, type Parsed } from './syntax'

const CODE_LINES = new WeakMap<Parsed, Set<number>>()

/**
 * The lines of a file that hold code: a token, or a part of a string or of the text of a JSX element. Blank lines and comments do not.
 * Made once for a file and kept.
 */
export function codeLines(file: Parsed): Set<number> {
  const known = CODE_LINES.get(file)
  if (known !== undefined) return known
  const lines = new Set<number>()
  for (const token of leavesOf(file.tree, file.tree)) {
    if (token.kind === ts.SyntaxKind.EndOfFileToken) continue
    const start = token.getStart(file.tree)
    const first = lineAt(file, start)
    file.text.slice(start, token.end).split('\n').forEach((text, offset) => {
      if (text.trim() !== '') lines.add(first + offset)
    })
  }
  CODE_LINES.set(file, lines)
  return lines
}

export function linesOfCode(file: Parsed): number {
  return codeLines(file).size
}

const COUNTS = new WeakMap<Set<number>, number[]>()

/** For each line number, how many lines of code come at or before it. Made once for a set of lines and kept. */
function countsUpTo(lines: Set<number>): number[] {
  const known = COUNTS.get(lines)
  if (known !== undefined) return known
  const counts = [0]
  for (let line = 1; line <= Math.max(0, ...lines); line += 1) counts.push((counts[line - 1] ?? 0) + (lines.has(line) ? 1 : 0))
  COUNTS.set(lines, counts)
  return counts
}

/** The lines of code between the first and the last line of a node. */
export function linesWithin(file: Parsed, node: ts.Node, lines: Set<number> = codeLines(file)): number {
  const counts = countsUpTo(lines)
  const first = lineAt(file, node.getStart(file.tree))
  const last = Math.min(lineAt(file, node.end), counts.length - 1)
  return (counts[last] ?? 0) - (counts[first - 1] ?? 0)
}

export function functionsOf(file: Parsed): ts.FunctionLikeDeclaration[] {
  return nodesOf(file).filter(isFunctionLike).filter((fn) => fn.body !== undefined)
}

function ownReturns(fn: ts.FunctionLikeDeclaration): ts.Node[] {
  if (fn.body === undefined) return []
  if (!ts.isBlock(fn.body)) return [fn.body]
  const found: ts.Node[] = []
  const visit = (node: ts.Node): void => {
    if (isFunctionLike(node)) return
    if (ts.isReturnStatement(node) && node.expression) found.push(node.expression)
    ts.forEachChild(node, visit)
  }
  ts.forEachChild(fn.body, visit)
  return found
}

/** A component: a function that returns JSX, directly or inside what it returns. */
export function returnsJsx(fn: ts.FunctionLikeDeclaration): boolean {
  return ownReturns(fn).some((expression) => nodesUnder(expression).some(isJsx))
}

/** The callback a test is written in: `it('says', () => { ... })`. */
export function callbackOf(fn: ts.Node, names: readonly string[]): boolean {
  const call = fn.parent
  if (!ts.isCallExpression(call) || !ts.isIdentifier(call.expression)) return false
  return names.includes(call.expression.text) && call.arguments.some((argument) => argument === fn)
}
