import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import type { SourceFile } from './file'
import { TOKENS_FILE } from './layout'
import type { Offender } from './offence'

/** One `property: value` of a style sheet, with the selector of its rule and its line. */
export interface Declaration {
  selector: string
  property: string
  value: string
  line: number
}

/** A comment becomes blanks of the same length, so that every line stays where it was. */
function withoutComments(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, (comment) => comment.replace(/[^\n]/g, ' '))
}

function declarationsIn(body: string, bodyStart: number, selector: string, text: string): Declaration[] {
  const found: Declaration[] = []
  let offset = bodyStart
  for (const part of body.split(';')) {
    const colon = part.indexOf(':')
    if (colon >= 0) {
      const first = offset + (part.length - part.trimStart().length)
      found.push({ selector, property: part.slice(0, colon).trim(), value: part.slice(colon + 1).trim(), line: text.slice(0, first).split('\n').length })
    }
    offset += part.length + 1
  }
  return found
}

/** Every declaration of a style sheet, in the innermost rule that holds it (a media query's rules too). */
export function declarationsOf(file: SourceFile): Declaration[] {
  const text = withoutComments(file.text)
  return [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap((match) => {
    const selector = (match[1] ?? '').trim().replace(/\s+/g, ' ')
    return declarationsIn(match[2] ?? '', (match.index ?? 0) + (match[1] ?? '').length + 1, selector, text)
  })
}

/** Every declaration of a style sheet that this test calls wrong, as an offender: the rule's selector and the declaration. */
export function offendersOf(file: SourceFile, wrong: (declaration: Declaration) => boolean): Offender[] {
  return declarationsOf(file).filter(wrong).map((declaration) => {
    const found = `${declaration.selector} { ${declaration.property}: ${declaration.value} }`
    return { path: file.path, line: declaration.line, found }
  })
}

/** The names of the custom properties a style sheet declares: `--focus`. */
export function customProperties(file: SourceFile): string[] {
  return declarationsOf(file).filter((declaration) => declaration.property.startsWith('--')).map((declaration) => declaration.property)
}

/** The tokens of the shared design: the custom properties of its tokens file. An app that adds tokens of its own adds them to these. */
export function sharedTokens(): string[] {
  const src = fileURLToPath(new URL('../../', import.meta.url))
  return customProperties({ path: TOKENS_FILE, text: readFileSync(`${src}${TOKENS_FILE}`, 'utf8') })
}
