import ts from 'typescript'
import { leavesOf, nodesUnder, type Parsed } from './syntax'

/** The names a binding declares. `{ id }` is left out: the name is also the key, and renaming it would rename the key. */
function declaredNames(name: ts.BindingName): string[] {
  if (ts.isIdentifier(name)) return [name.text]
  return name.elements.flatMap((element) => {
    if (ts.isOmittedExpression(element)) return []
    const isKey = ts.isObjectBindingPattern(name) && element.propertyName === undefined && ts.isIdentifier(element.name)
    return isKey ? [] : declaredNames(element.name)
  })
}

/** The variables a function declares for itself: its parameters, its `const`s and `let`s, and the functions inside it. */
function localsOf(fn: ts.FunctionLikeDeclaration): Set<string> {
  const names = new Set<string>()
  for (const node of nodesUnder(fn)) {
    if (ts.isParameter(node) || ts.isVariableDeclaration(node)) declaredNames(node.name).forEach((name) => names.add(name))
    if (ts.isFunctionDeclaration(node) && node !== fn && node.name) names.add(node.name.text)
  }
  return names
}

/** A name that is a property or an attribute, not a variable: renaming a variable never renames it. */
function isPropertyName(leaf: ts.Node): boolean {
  const parent = leaf.parent
  return (ts.isPropertyAccessExpression(parent) && parent.name === leaf)
    || (ts.isQualifiedName(parent) && parent.right === leaf)
    || (ts.isBindingElement(parent) && parent.propertyName === leaf)
    || ((ts.isPropertyAssignment(parent) || ts.isPropertySignature(parent) || ts.isPropertyDeclaration(parent)
      || ts.isMethodDeclaration(parent)) && parent.name === leaf)
    || ts.isShorthandPropertyAssignment(parent)
    || ts.isJsxAttribute(parent)
}

const MODIFIERS = [ts.SyntaxKind.ExportKeyword, ts.SyntaxKind.DefaultKeyword]

/**
 * A function as one line of words that stays the same when a comment or a blank line is added, when the variables are renamed
 * (each by the order it is first used in), and when the function is exported or not. Two functions with one such line are one copied twice.
 */
export function fingerprint(file: Parsed, fn: ts.FunctionLikeDeclaration): string {
  const locals = localsOf(fn)
  const numbered = new Map<string, string>()
  const wordOf = (leaf: ts.Node): string => {
    const text = leaf.kind === ts.SyntaxKind.JsxText ? leaf.getText(file.tree).replace(/\s+/g, ' ').trim() : leaf.getText(file.tree)
    if (!ts.isIdentifier(leaf) || !locals.has(text) || isPropertyName(leaf)) return text
    if (!numbered.has(text)) numbered.set(text, `v${numbered.size}`)
    return numbered.get(text) ?? text
  }
  return leavesOf(fn, file.tree)
    .filter((leaf) => leaf !== fn.name && !(leaf.parent === fn && MODIFIERS.includes(leaf.kind)))
    .map(wordOf)
    .filter((word) => word !== '')
    .join(' ')
}
