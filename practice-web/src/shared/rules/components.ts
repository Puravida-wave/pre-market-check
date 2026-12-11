import ts from 'typescript'
import { returnsJsx } from './size'
import { isFunctionLike, nodesOf, type Parsed } from './syntax'

/** A function a file gives a name to. */
export interface Named {
  name: string
  fn: ts.FunctionLikeDeclaration
}

/** A function a file declares at its top level, and whether the file exports it. */
export interface Declared extends Named {
  exported: boolean
}

function hasExport(node: ts.Node): boolean {
  const modifiers = ts.canHaveModifiers(node) ? ts.getModifiers(node) ?? [] : []
  return modifiers.some((modifier) => modifier.kind === ts.SyntaxKind.ExportKeyword)
}

/** The function an initializer is: itself, or the one wrapped in `memo(...)` or `forwardRef(...)`. */
function functionIn(initializer: ts.Expression): ts.FunctionLikeDeclaration | undefined {
  if (isFunctionLike(initializer)) return initializer
  const wrapped = ts.isCallExpression(initializer) ? initializer.arguments : []
  for (const argument of wrapped) {
    if (isFunctionLike(argument)) return argument
  }
  return undefined
}

/** The function a declaration names: `function A() {}`, or one variable of `const A = () => ...` (also in `memo(...)`). */
function namedBy(node: ts.Node): Named[] {
  if (ts.isFunctionDeclaration(node)) return node.name ? [{ name: node.name.text, fn: node }] : []
  const fn = ts.isVariableDeclaration(node) && node.initializer ? functionIn(node.initializer) : undefined
  return fn && ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) ? [{ name: node.name.text, fn }] : []
}

function declaredBy(statement: ts.Statement): Declared[] {
  const exported = hasExport(statement)
  const named = ts.isVariableStatement(statement) ? statement.declarationList.declarations.flatMap(namedBy) : namedBy(statement)
  return named.map((one) => ({ ...one, exported }))
}

/** The names a file exports with `export { A, B }` or `export default A`. */
function namedExports(tree: ts.SourceFile): Set<string> {
  const names = new Set<string>()
  for (const statement of tree.statements) {
    if (ts.isExportDeclaration(statement) && !statement.moduleSpecifier && statement.exportClause && ts.isNamedExports(statement.exportClause)) {
      statement.exportClause.elements.forEach((element) => names.add((element.propertyName ?? element.name).text))
    }
    if (ts.isExportAssignment(statement) && ts.isIdentifier(statement.expression)) names.add(statement.expression.text)
  }
  return names
}

export function declaredFunctions(file: Parsed): Declared[] {
  const named = namedExports(file.tree)
  return file.tree.statements.flatMap(declaredBy).map((declared) => ({ ...declared, exported: declared.exported || named.has(declared.name) }))
}

/** The components a file exports: the functions it declares, exports and that return JSX. */
export function exportedComponents(file: Parsed): Declared[] {
  return declaredFunctions(file).filter((declared) => declared.exported && returnsJsx(declared.fn))
}

/** Every component a file names, wherever it lies, exported or not: a component inside another one is a second component too. */
export function everyComponent(file: Parsed): Named[] {
  return nodesOf(file).flatMap(namedBy).filter((named) => returnsJsx(named.fn))
}
