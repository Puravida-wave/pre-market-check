/**
 * A reader of stylesheets for the tests that check what the App's CSS says (the bar's height, its colour, the tokens it uses). It reads flat rules and one
 * level of `@media`; that is all the App's files hold. A test of how the page looks in a browser belongs to the harness of phase B, which draws it.
 */

/** The text of a stylesheet without its comments. */
export function withoutComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, '')
}

/** The declarations of the first rule with exactly this selector (as `property -> value`, the last one winning), or undefined when there is none. */
export function declarationsOf(css: string, selector: string): Map<string, string> | undefined {
  const text = withoutComments(css)
  const start = text.search(new RegExp(`(^|[}\\s])${escapeForPattern(selector)}\\s*\\{`))
  if (start < 0) return undefined
  const open = text.indexOf('{', start)
  const close = text.indexOf('}', open)
  const declarations = new Map<string, string>()
  for (const part of splitDeclarations(text.slice(open + 1, close))) {
    const colon = part.indexOf(':')
    if (colon > 0) declarations.set(part.slice(0, colon).trim(), part.slice(colon + 1).trim())
  }
  return declarations
}

/** Every `--name` a stylesheet reads with `var(--name)`. */
export function tokensUsed(css: string): Set<string> {
  const found = [...withoutComments(css).matchAll(/var\(\s*(--[\w-]+)/g)]
  return new Set(found.flatMap(([, token]) => (token === undefined ? [] : [token])))
}

/** Every declaration a stylesheet writes, in every rule, in order. */
export function declarationsIn(css: string): Array<{ property: string; value: string }> {
  const found = [...withoutComments(css).matchAll(/([\w-]+)\s*:([^;{}]*)(?:;|(?=\}))/g)]
  return found.flatMap(([, property, value]) => (property === undefined || value === undefined ? [] : [{ property, value: value.trim() }]))
}

function escapeForPattern(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/** `a: b; c: url("x;y")` is two declarations: a semicolon inside quotes or brackets does not end one. */
function splitDeclarations(body: string): string[] {
  const parts: string[] = []
  let depth = 0
  let quote: string | undefined
  let current = ''
  for (const letter of body) {
    if (quote !== undefined) {
      if (letter === quote) quote = undefined
    } else if (letter === '"' || letter === "'") quote = letter
    else if (letter === '(') depth += 1
    else if (letter === ')') depth -= 1
    else if (letter === ';' && depth === 0) {
      parts.push(current)
      current = ''
      continue
    }
    current += letter
  }
  if (current.trim() !== '') parts.push(current)
  return parts
}
