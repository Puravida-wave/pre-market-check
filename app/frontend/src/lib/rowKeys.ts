import { next } from './counting'

/**
 * A key for each text, the same each time: the text itself, and for a text that comes again, the text and which time. For a list that may hold the
 * same line twice.
 */
export function uniqueKeys(texts: readonly string[]): string[] {
  const used = new Set<string>()
  return texts.map((text) => {
    let key = text
    for (let time = 1; used.has(key); time = next(time)) key = `${text}#${time}`
    used.add(key)
    return key
  })
}

/** Each text with its key, for a list that is drawn from texts alone. */
export function keyedTexts(texts: readonly string[]): { key: string; text: string }[] {
  const keys = uniqueKeys(texts)
  return texts.map((text, at) => ({ key: keys[at] ?? text, text }))
}

/** Each row with its key: what tells it from the others, and for a row that comes again, which time. For a table of the server's rows. */
export function keyedRows<T>(rows: readonly T[], keyOf: (row: T) => string): { key: string; row: T }[] {
  const keys = uniqueKeys(rows.map(keyOf))
  return rows.map((row, at) => ({ key: keys[at] ?? keyOf(row), row }))
}
