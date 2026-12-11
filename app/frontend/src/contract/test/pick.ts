// Reads facts out of a recorded answer by a path, so a test names where a fact is and never what it is.
import { isRecord } from './theirs'

const EACH_ROW = '[]'
const FIRST_ROW = '[0]'
const EACH_VALUE = '{}'

const ENDINGS = [EACH_ROW, FIRST_ROW, EACH_VALUE]

/** The key a step names: the step without its ending (`[]`, `[0]` or `{}`), when it has one. */
function keyOf(step: string): string {
  const ending = ENDINGS.find((one) => step.endsWith(one))
  return ending === undefined ? step : step.slice(0, -ending.length)
}

function into(value: unknown, step: string): unknown[] {
  const next = isRecord(value) ? value[keyOf(step)] : undefined
  if (next === undefined || next === null) return []
  if (step.endsWith(FIRST_ROW)) return Array.isArray(next) && next.length > 0 ? [next[0]] : []
  if (step.endsWith(EACH_ROW)) return Array.isArray(next) ? [...next] : []
  if (step.endsWith(EACH_VALUE)) return isRecord(next) ? Object.values(next) : []
  return [next]
}

/**
 * Every value at a path of an answer: `markets[].blockers[].owner`, `roles{}.label`. A step that ends in `[]` walks each row of a list, one that ends in
 * `[0]` takes only its first row (the newest, in a list the server gives newest first), and one that ends in `{}` walks each value of an object whose keys
 * are data. A key that is not there, or is null, gives nothing.
 */
export function valuesAt(value: unknown, path: string): unknown[] {
  return path.split('.').reduce<unknown[]>((found, step) => found.flatMap((one) => into(one, step)), [value])
}

/** The texts at a path, each once, without the empty ones: a blank is not a fact a page can show. */
export function textsAt(value: unknown, path: string): string[] {
  const texts = valuesAt(value, path).filter((found): found is string => typeof found === 'string' && found.trim() !== '')
  return [...new Set(texts)]
}
