import ts from 'typescript'
import { readRepoFile } from '@shared/rules/guides'
import type { Offender, Rule } from '@shared/rules/offence'
import { nodesOf, offenderAt, type Parsed } from '@shared/rules/syntax'
import { importsOf, type Import } from './modules'
import { inFolder, isTestCode } from './source'

const ROUTES_FILE = 'app/screens.ts'
/** The file that builds the router from the table, and the folder of the bar that draws its tabs. */
const ROUTER_FILE = 'app/router.tsx'
const BAR_FOLDER = 'app/layout'
const GUIDE = 'docs/dashboard/contract.md'
/** The names the Vite settings must not use to quiet or raise the size warning of a chunk. */
const QUIET_WARNING = ['chunkSizeWarningLimit', 'onwarn', 'onLog']

/** The route table: an exported list of `app/screens.ts`, and what it holds. */
export interface Table {
  name: string
  entries: ts.Expression[]
}

function unwrap(expression: ts.Expression): ts.Expression {
  const wrapped = ts.isAsExpression(expression) || ts.isSatisfiesExpression(expression) || ts.isParenthesizedExpression(expression)
  return wrapped ? unwrap(expression.expression) : expression
}

function isExported(statement: ts.VariableStatement): boolean {
  return (ts.getModifiers(statement) ?? []).some((modifier) => modifier.kind === ts.SyntaxKind.ExportKeyword)
}

/** The exported lists of a file, each as a table. */
export function tablesOf(file: Parsed): Table[] {
  return file.tree.statements.filter(ts.isVariableStatement).filter(isExported)
    .flatMap((statement) => statement.declarationList.declarations)
    .flatMap((declaration) => {
      const list = declaration.initializer ? unwrap(declaration.initializer) : undefined
      return list && ts.isArrayLiteralExpression(list) ? [{ name: declaration.name.getText(), entries: [...list.elements] }] : []
    })
}

/** The id of an entry of the table: the string of its `id` property, or nothing when it has none. */
export function idOf(entry: ts.Expression): string {
  const given = ts.isObjectLiteralExpression(entry) ? entry.properties.find((p) => ts.isPropertyAssignment(p) && p.name.getText() === 'id') : undefined
  const value = given !== undefined && ts.isPropertyAssignment(given) ? given.initializer : undefined
  return value !== undefined && ts.isStringLiteralLike(value) ? value.text : ''
}

interface Found {
  file: Parsed
  table: Table
}

function theTable(files: Parsed[]): Found | undefined {
  const file = files.find((candidate) => candidate.path === ROUTES_FILE)
  const [table] = file ? tablesOf(file) : []
  return file && table ? { file, table } : undefined
}

const nothing = (found: string): Offender[] => [{ path: ROUTES_FILE, line: 1, found }]

export const ONE_ROUTE_TABLE: Rule<Parsed[]> = {
  sentence: 'There is one route table, an exported list in app/screens.ts: the bar and the screens are both built from it.',
  find: (files) => {
    const file = files.find((candidate) => candidate.path === ROUTES_FILE)
    if (file === undefined) return nothing(`there is no ${ROUTES_FILE}`)
    const count = tablesOf(file).length
    return count === 1 ? [] : nothing(`${ROUTES_FILE} exports ${count} lists, not one`)
  },
}

/**
 * The screens a guide lists, in the order of its tabs: the row of the top bar names each tab in bold (`**Today**`), and the row of each screen gives
 * its address (`| **To decide** (`#/to-decide`) |`). A tab with no row of its own is left out, so the table and the guide then differ.
 */
export function screensOfGuide(text: string): string[] {
  const address = new Map([...text.matchAll(/^\| \*\*([^*]+)\*\* \(`#\/([a-z-]+)`/gm)].map((match) => [match[1] ?? '', match[2] ?? '']))
  const tabs = /^\| The top bar \|([^\n]*)$/m.exec(text)?.[1] ?? ''
  return [...tabs.matchAll(/\*\*([^*]+)\*\*/g)].flatMap((match) => {
    const found = address.get(match[1] ?? '')
    return found === undefined ? [] : [found]
  })
}

/** The rule that the route table holds the screens of a guide. The guide is read when the rule runs. */
export function tableHoldsScreensOf(read: () => string | undefined): Rule<Parsed[]> {
  return {
    sentence: `The route table holds the screens ${GUIDE} lists, one for each tab of the top bar with a row of its own (#/name), in the order of the tabs.`,
    find: (files) => {
      const text = read()
      const found = theTable(files)
      const listed = text === undefined ? [] : screensOfGuide(text)
      const held = found ? found.table.entries.map(idOf) : []
      if (listed.length === 0) return nothing(`${GUIDE} lists no screen I can read`)
      const differs = nothing(`the table holds: ${held.join(', ') || 'nothing I can read'}; the guide lists: ${listed.join(', ')}`)
      return held.join(',') === listed.join(',') ? [] : differs
    },
  }
}

export const THE_TABLE_HOLDS_THE_GUIDES_SCREENS = tableHoldsScreensOf(() => readRepoFile(GUIDE))

/** Whether a row of the table has a `load`: a property, a method or a shorthand of that name. */
function hasLoad(entry: ts.Expression): boolean {
  return ts.isObjectLiteralExpression(entry) && entry.properties.some((property) => property.name?.getText() === 'load')
}

export const EVERY_SCREEN_IS_LAZY: Rule<Parsed[]> = {
  sentence: 'Every row of app/screens.ts has a `load` that fetches the screen: each screen is its own chunk, fetched when it is opened.',
  find: (files) => {
    const found = theTable(files)
    if (found === undefined) return []
    return found.table.entries.filter((entry) => !hasLoad(entry)).map((entry) => offenderAt(found.file, entry, `${idOf(entry) || 'an entry'} has no load`))
  },
}

/** `screens.map(...)`: a file that draws one thing for each screen it is given. */
function drawsEachScreen(file: Parsed): boolean {
  return nodesOf(file).some((node) => ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)
    && node.expression.name.text === 'map' && node.expression.expression.getText() === 'screens')
}

export const THE_BAR_IS_BUILT_FROM_THE_TABLE: Rule<Parsed[]> = {
  sentence: `The bar is built from the route table: ${ROUTER_FILE} imports it from screens.ts, and a file of ${BAR_FOLDER}/ draws a tab for each screen given.`,
  find: (files) => {
    const found = theTable(files)
    if (found === undefined) return []
    const router = files.find((file) => file.path === ROUTER_FILE)
    const importsTable = (entry: Import): boolean => entry.target === 'app/screens' && !entry.dynamic && entry.names.includes(found.table.name)
    const handsItOn = router !== undefined && importsOf(router).some(importsTable)
    const draws = files.some((file) => inFolder(file.path, BAR_FOLDER) && !isTestCode(file.path) && drawsEachScreen(file))
    return [
      ...(handsItOn ? [] : nothing(`${ROUTER_FILE} does not import ${found.table.name} from screens.ts`)),
      ...(draws ? [] : nothing(`no file of ${BAR_FOLDER}/ draws a tab for each of the screens it is given`)),
    ]
  },
}

export const SCREENS_ARE_ONLY_LOADED_LAZILY: Rule<Parsed[]> = {
  sentence: `Only ${ROUTES_FILE} reaches a screen, and only with import(): a static import puts the screen in the first chunk.`,
  find: (files) => {
    const found = theTable(files)
    if (found === undefined) return []
    const screens = importsOf(found.file).filter((entry) => entry.dynamic && entry.target !== null).map((entry) => entry.target)
    return files.filter((file) => file.path !== ROUTES_FILE && !isTestCode(file.path)).flatMap((file) => importsOf(file)
      .filter((entry) => !entry.dynamic && screens.includes(entry.target))
      .map((entry) => ({ path: file.path, line: entry.line, found: `imports ${entry.specifier}` })))
  },
}

function isSettingOrMethod(node: ts.Node): node is ts.PropertyAssignment | ts.MethodDeclaration | ts.ShorthandPropertyAssignment {
  return ts.isPropertyAssignment(node) || ts.isMethodDeclaration(node) || ts.isShorthandPropertyAssignment(node)
}

export const THE_SIZE_WARNING_STAYS_ON: Rule<Parsed> = {
  sentence: `Vite's size warning stays on: the build config does not set ${QUIET_WARNING.join(', ')}. Split the chunk instead.`,
  find: (file) => nodesOf(file).filter(isSettingOrMethod)
    .filter((node) => QUIET_WARNING.includes(node.name.getText()))
    .map((node) => offenderAt(file, node, node.getText().slice(0, 50))),
}

export const ROUTE_RULES = [
  ONE_ROUTE_TABLE, THE_TABLE_HOLDS_THE_GUIDES_SCREENS, EVERY_SCREEN_IS_LAZY, THE_BAR_IS_BUILT_FROM_THE_TABLE, SCREENS_ARE_ONLY_LOADED_LAZILY,
]
