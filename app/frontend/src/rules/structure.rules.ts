import ts from 'typescript'
import { everyComponent } from '@shared/rules/components'
import type { Offender, Rule } from '@shared/rules/offence'
import { codeLines, functionsOf, linesOfCode, linesWithin, returnsJsx } from '@shared/rules/size'
import { isFunctionLike, lineAt, nodesOf, nodesUnder, offenderAt, type Parsed } from '@shared/rules/syntax'
import { callbackOf } from './testcalls'

/** The limits, in lines of code (a blank line and a comment do not count) and in the characters of one line. */
const MAX = { tsxFile: 150, tsFile: 200, component: 80, test: 60, other: 40, width: 160 }

function limitOf(fn: ts.FunctionLikeDeclaration): number {
  if (callbackOf(fn, ['describe'])) return Infinity
  if (callbackOf(fn, ['it', 'test'])) return MAX.test
  return returnsJsx(fn) ? MAX.component : MAX.other
}

function nameOf(fn: ts.FunctionLikeDeclaration): string {
  if (fn.name) return fn.name.getText()
  return ts.isVariableDeclaration(fn.parent) ? fn.parent.name.getText() : 'a function with no name'
}

export const FILE_SIZE: Rule<Parsed> = {
  sentence: `A .tsx file is at most ${MAX.tsxFile} lines of code and a .ts file at most ${MAX.tsFile}: split it.`,
  find: (file) => {
    const limit = file.path.endsWith('.tsx') ? MAX.tsxFile : MAX.tsFile
    const lines = linesOfCode(file)
    return lines > limit ? [{ path: file.path, line: 1, found: `${lines} lines of code, at most ${limit}` }] : []
  },
}

export const FUNCTION_SIZE: Rule<Parsed> = {
  sentence: `A component is at most ${MAX.component} lines of code, a test ${MAX.test} and any other function ${MAX.other}: split it.`,
  find: (file) => {
    const lines = codeLines(file)
    return functionsOf(file)
      .map((fn) => ({ fn, size: linesWithin(file, fn, lines) }))
      .filter(({ fn, size }) => size > limitOf(fn))
      .map(({ fn, size }) => offenderAt(file, fn, `${nameOf(fn)} has ${size} lines, at most ${limitOf(fn)}`))
  },
}

export const ONE_COMPONENT: Rule<Parsed> = {
  sentence: 'One component per .tsx file, exported or not: give each its own file.',
  find: (file) => {
    const components = everyComponent(file)
    const names = components.map((component) => component.name).join(', ')
    return components.slice(1).map((component) => offenderAt(file, component.fn, `${components.length} components: ${names}`))
  },
}

export const NO_WIDE_LINE: Rule<Parsed> = {
  sentence: `A line is at most ${MAX.width} characters wide: break it, or split what it does.`,
  find: (file) => file.text.split('\n').flatMap((text, index) => {
    const width = text.replace(/\r$/, '').length
    return width > MAX.width ? [{ path: file.path, line: index + 1, found: `${width} characters, at most ${MAX.width}` }] : []
  }),
}

/** The names the index goes by in a function: `index` itself, then each `const at = index` and `const id = `row-${index}`` that renames it, and theirs. */
function withItsAliases(index: string, scope: ts.Node): string[] {
  const names = [index]
  for (let again = true; again;) {
    const renamed = nodesUnder(scope).filter(ts.isVariableDeclaration)
      .filter((found) => ts.isIdentifier(found.name) && !names.includes(found.name.text) && found.initializer !== undefined)
      .filter((found) => nodesUnder(found.initializer ?? found).filter(ts.isIdentifier).some((id) => names.includes(id.text)))
    names.push(...renamed.flatMap((found) => (ts.isIdentifier(found.name) ? [found.name.text] : [])))
    again = renamed.length > 0
  }
  return names
}

/** The names of the second parameters of the functions around a node that are handed to a call (`rows.map((row, index) => ...)`), and what they become. */
function indexNamesAround(node: ts.Node): string[] {
  const names: string[] = []
  for (let up: ts.Node | undefined = node.parent; up !== undefined; up = up.parent) {
    const second = isFunctionLike(up) && ts.isCallExpression(up.parent) ? up.parameters[1] : undefined
    if (second && ts.isIdentifier(second.name)) names.push(...withItsAliases(second.name.text, up))
  }
  return names
}

function keyExpression(node: ts.Node): ts.Expression | undefined {
  const isKey = ts.isJsxAttribute(node) && node.name.getText() === 'key'
  return isKey && node.initializer && ts.isJsxExpression(node.initializer) ? node.initializer.expression : undefined
}

function usesIndex(key: ts.Expression, names: string[]): boolean {
  return nodesUnder(key).filter(ts.isIdentifier).some((id) => names.includes(id.text) && !(ts.isPropertyAccessExpression(id.parent) && id.parent.name === id))
}

export const NO_INDEX_KEY: Rule<Parsed> = {
  sentence: 'No array index as a React key: key a row by what it is.',
  find: (file): Offender[] => nodesOf(file).flatMap((node) => {
    const key = keyExpression(node)
    const line = lineAt(file, node.getStart(file.tree))
    return key && usesIndex(key, indexNamesAround(node)) ? [{ path: file.path, line, found: `key={${key.getText()}}` }] : []
  }),
}

/** What the shape asks of every file, and what it asks only of the files that draw a screen. */
export const SIZE_RULES = [FILE_SIZE, FUNCTION_SIZE, NO_WIDE_LINE]

export const NO_STYLE_PROP: Rule<Parsed> = {
  sentence: 'No style prop: a look is written in a .css file, with the tokens, where the style rules read it.',
  find: (file) => nodesOf(file).filter(ts.isJsxAttribute).filter((node) => node.name.getText() === 'style')
    .map((node) => offenderAt(file, node, node.getText().slice(0, 50))),
}

export const COMPONENT_RULES = [ONE_COMPONENT, NO_INDEX_KEY, NO_STYLE_PROP]
