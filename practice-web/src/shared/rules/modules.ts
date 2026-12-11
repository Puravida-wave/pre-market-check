import { posix } from 'node:path'
import ts from 'typescript'
import { lineAt, nodesOf, type Parsed } from './syntax'

/** One import of a file. `target` is where it points, from `src/` and with no extension, or null when it names a package. */
export interface Import {
  specifier: string
  target: string | null
  line: number
  dynamic: boolean
  names: string[]
  /** The names the file uses for what it imports. */
  bound: string[]
}

/** Where an import written in the file `from` (a path from `src/`) points, from `src/`. */
export function resolve(from: string, specifier: string): string | null {
  return specifier.startsWith('.') ? posix.normalize(posix.join(posix.dirname(from), specifier)) : null
}

/** The names a file imports as they are exported: `{ A as B }` is A. */
function namesOf(declaration: ts.ImportDeclaration): string[] {
  const bindings = declaration.importClause?.namedBindings
  return bindings && ts.isNamedImports(bindings) ? bindings.elements.map((element) => (element.propertyName ?? element.name).text) : []
}

/** The names an import gives the file to use: the default one, the namespace one (`* as all`), and each named one as it is renamed. */
function boundBy(declaration: ts.ImportDeclaration): string[] {
  const clause = declaration.importClause
  const bindings = clause?.namedBindings
  const named = bindings && ts.isNamedImports(bindings) ? bindings.elements.map((element) => element.name.text) : []
  const namespace = bindings && ts.isNamespaceImport(bindings) ? [bindings.name.text] : []
  return [...(clause?.name ? [clause.name.text] : []), ...namespace, ...named]
}

function staticImport(file: Parsed, from: string, node: ts.Node): Import[] {
  const declared = ts.isImportDeclaration(node) || ts.isExportDeclaration(node) ? node.moduleSpecifier : undefined
  if (declared === undefined || !ts.isStringLiteral(declared)) return []
  const [names, bound] = ts.isImportDeclaration(node) ? [namesOf(node), boundBy(node)] : [[], []]
  return [{ specifier: declared.text, target: resolve(from, declared.text), line: lineAt(file, node.getStart(file.tree)), dynamic: false, names, bound }]
}

function dynamicImport(file: Parsed, from: string, node: ts.Node): Import[] {
  if (!ts.isCallExpression(node) || node.expression.kind !== ts.SyntaxKind.ImportKeyword) return []
  const [argument] = node.arguments
  if (argument === undefined || !ts.isStringLiteralLike(argument)) return []
  return [{ specifier: argument.text, target: resolve(from, argument.text), line: lineAt(file, node.getStart(file.tree)), dynamic: true, names: [], bound: [] }]
}

/** Every import and re-export of a file, static and dynamic. `base` is the folder of `src` that the file's path is counted from. */
export function importsOf(file: Parsed, base = ''): Import[] {
  const from = base === '' ? file.path : `${base}/${file.path}`
  return nodesOf(file).flatMap((node) => [...staticImport(file, from, node), ...dynamicImport(file, from, node)])
}
