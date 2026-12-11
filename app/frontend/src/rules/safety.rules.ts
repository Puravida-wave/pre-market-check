import ts from 'typescript'
import type { Offender, Rule } from '@shared/rules/offence'
import { nodesOf, offenderAt, type Parsed } from '@shared/rules/syntax'

const RAW_HTML = ['dangerouslySetInnerHTML', 'innerHTML', 'outerHTML', 'insertAdjacentHTML', 'createContextualFragment', 'setHTMLUnsafe', 'srcdoc', 'srcDoc']
const BROWSER_STORES = ['localStorage', 'sessionStorage', 'indexedDB', 'caches', 'cookieStore', 'openDatabase']
/** The names that hold the browser's own globals: `window['local' + 'Storage']` reaches a store without writing its name. */
const GLOBALS = ['window', 'globalThis', 'self', 'top', 'parent', 'frames']
const OTHER_CHANNELS = ['WebSocket', 'EventSource', 'sendBeacon', 'importScripts']
/** An address that leaves the page for another host, with a scheme or without one (`//host`). */
const OTHER_HOST = /^((https?|wss?|ftp|file):\/\/|\/\/[^/\s])/i
/** The one host the page may name: its own server, the loopback address that the dashboard and the start page print and open
 * (docs/dashboard/contract.md, ruling 11). */
const OWN_HOST = /^http:\/\/(127\.0\.0\.1|localhost|\[::1\])(:\d*)?(\/|$)/i

function named(file: Parsed, names: readonly string[]): Offender[] {
  return nodesOf(file).filter(ts.isIdentifier).filter((node) => names.includes(node.text)).map((node) => offenderAt(file, node, node.text))
}

function property(file: Parsed, object: string, names: readonly string[]): Offender[] {
  return nodesOf(file).filter(ts.isPropertyAccessExpression)
    .filter((node) => ts.isIdentifier(node.expression) && node.expression.text === object && names.includes(node.name.text))
    .map((node) => offenderAt(file, node, node.getText()))
}

/** `window[name]`: a global reached by a name the rule cannot read, or by the name of a store written as a string. */
function computedGlobals(file: Parsed): Offender[] {
  return nodesOf(file).filter(ts.isElementAccessExpression)
    .filter((node) => ts.isIdentifier(node.expression) && GLOBALS.includes(node.expression.text))
    .filter((node) => !ts.isStringLiteralLike(node.argumentExpression) || BROWSER_STORES.includes(node.argumentExpression.text))
    .map((node) => offenderAt(file, node, node.getText().slice(0, 40)))
}

function textOf(node: ts.Node): string | undefined {
  return ts.isStringLiteralLike(node) || ts.isTemplateHead(node) ? node.text : undefined
}

export const NO_RAW_HTML: Rule<Parsed> = {
  sentence: 'The page never puts text in as HTML: no dangerouslySetInnerHTML, innerHTML, outerHTML, insertAdjacentHTML, document.write or srcdoc.',
  find: (file) => [...named(file, RAW_HTML), ...property(file, 'document', ['write', 'writeln'])],
}

/** `Function`, `window.Function` and `globalThis['Function']`: the constructor that makes a function from text, by whichever way it is reached. */
function isFunctionConstructor(callee: ts.Expression): boolean {
  if (ts.isPropertyAccessExpression(callee)) return callee.name.text === 'Function'
  if (ts.isElementAccessExpression(callee)) return ts.isStringLiteralLike(callee.argumentExpression) && callee.argumentExpression.text === 'Function'
  return ts.isIdentifier(callee) && callee.text === 'Function'
}

export const NO_TEXT_AS_CODE: Rule<Parsed> = {
  sentence: 'The page never runs text as code: no eval, no new Function, no window.Function.',
  find: (file) => [
    ...named(file, ['eval']),
    ...nodesOf(file).filter((node) => (ts.isNewExpression(node) || ts.isCallExpression(node)) && isFunctionConstructor(node.expression))
      .map((node) => offenderAt(file, node, node.getText().slice(0, 40))),
  ],
}

export const NO_CONSOLE: Rule<Parsed> = {
  sentence: 'No console output and no debugger: a person is told on the page, or not at all.',
  find: (file) => [
    ...named(file, ['console']),
    ...nodesOf(file).filter((node) => node.kind === ts.SyntaxKind.DebuggerStatement).map((node) => offenderAt(file, node, 'debugger')),
  ],
}

export const NOTHING_STORED: Rule<Parsed> = {
  sentence: `Nothing is stored in the browser: no ${BROWSER_STORES.join(', ')} or document.cookie, and no global reached by a computed name.`,
  find: (file) => [...named(file, BROWSER_STORES), ...property(file, 'document', ['cookie']), ...computedGlobals(file)],
}

function isOtherHost(text: string | undefined): boolean {
  return text !== undefined && OTHER_HOST.test(text) && !OWN_HOST.test(text)
}

export const NOTHING_FROM_ANOTHER_HOST: Rule<Parsed> = {
  sentence: `Nothing from another host: no address with a scheme or a //host, and no ${OTHER_CHANNELS.join(', ')}. `
    + "The page's own loopback address is the one exception.",
  find: (file) => [
    ...nodesOf(file).filter((node) => isOtherHost(textOf(node))).map((node) => offenderAt(file, node, (textOf(node) ?? '').slice(0, 40))),
    ...named(file, OTHER_CHANNELS),
  ],
}

export const SAFETY_RULES = [NO_RAW_HTML, NO_TEXT_AS_CODE, NO_CONSOLE, NOTHING_STORED, NOTHING_FROM_ANOTHER_HOST]
