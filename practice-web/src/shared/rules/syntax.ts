import ts from 'typescript'
import type { Offender } from './offence'
import type { SourceFile } from './file'

/** A source file read by the TypeScript compiler. Rules about syntax look at this tree and never at the text. */
export interface Parsed extends SourceFile {
  tree: ts.SourceFile
}

export function parse(file: SourceFile): Parsed {
  const kind = file.path.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS
  return { ...file, tree: ts.createSourceFile(file.path, file.text, ts.ScriptTarget.ES2020, true, kind) }
}

/** A sample as a rule's own tests write it: a string of source, read as a `.tsx` file. */
export function parseSample(text: string, path = 'sample.tsx'): Parsed {
  return parse({ path, text })
}

/** Every node under this one, the node first, in the order of the text. */
export function nodesUnder(node: ts.Node): ts.Node[] {
  const found: ts.Node[] = []
  const visit = (at: ts.Node): void => {
    found.push(at)
    ts.forEachChild(at, visit)
  }
  visit(node)
  return found
}

const ALL_NODES = new WeakMap<Parsed, ts.Node[]>()

/** Every node of a file. The list is made once for a file and kept, as many rules ask for it. */
export function nodesOf(file: Parsed): ts.Node[] {
  const known = ALL_NODES.get(file)
  if (known !== undefined) return known
  const made = nodesUnder(file.tree)
  ALL_NODES.set(file, made)
  return made
}

export function lineAt(file: Parsed, position: number): number {
  return file.tree.getLineAndCharacterOfPosition(position).line + 1
}

/** An offender at the first line of a node. */
export function offenderAt(file: Parsed, node: ts.Node, found: string): Offender {
  return { path: file.path, line: lineAt(file, node.getStart(file.tree)), found }
}

/** The name a call is made by, as written: `it`, `vi.useFakeTimers`, `describe.skip`. Empty when it is not a plain name. */
export function calleeName(call: ts.CallExpression): string {
  return ts.isIdentifier(call.expression) || ts.isPropertyAccessExpression(call.expression) ? call.expression.getText() : ''
}

export function isFunctionLike(node: ts.Node): node is ts.FunctionLikeDeclaration {
  return ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isArrowFunction(node) || ts.isMethodDeclaration(node)
    || ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node) || ts.isConstructorDeclaration(node)
}

export function isJsx(node: ts.Node): boolean {
  return ts.isJsxElement(node) || ts.isJsxSelfClosingElement(node) || ts.isJsxFragment(node)
}

/** The comments of a file. A comment lies between two tokens, so what is between two tokens, less the blanks, is comments only. */
export function commentsOf(file: Parsed): { text: string; line: number }[] {
  const found: { text: string; line: number }[] = []
  let from = 0
  for (const token of leavesOf(file.tree, file.tree)) {
    const gap = file.text.slice(from, token.getStart(file.tree))
    for (const match of gap.matchAll(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g)) {
      found.push({ text: match[0], line: lineAt(file, from + (match.index ?? 0)) })
    }
    from = token.end
  }
  return found
}

/** The tokens of a tree, in order. The comments of the documentation (JSDoc) are not tokens. */
export function leavesOf(node: ts.Node, tree: ts.SourceFile): ts.Node[] {
  const children = node.getChildren(tree).filter((child) => !(child.kind >= ts.SyntaxKind.FirstJSDocNode && child.kind <= ts.SyntaxKind.LastJSDocNode))
  return children.length === 0 ? [node] : children.flatMap((child) => leavesOf(child, tree))
}
