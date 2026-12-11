import { declaredFunctions } from './components'
import { fingerprint } from './copies'
import type { Placed, Root } from './layout'
import type { Offender, Rule } from './offence'
import { codeLines, linesWithin } from './size'
import { lineAt, type Parsed } from './syntax'

/** A function is long enough to be copied when it has this many lines of code. */
const COPIED_FROM = 6

/** The shared parts first, then Practice, then the App: the first of a pair is the one that is kept. */
const ORDER: readonly Root[] = ['shared', 'practice', 'app']

export interface Where {
  root: Root
  path: string
  line: number
  name: string
  exported: boolean
  size: number
  print: string
}

function declarationsOf(file: Placed<Parsed>): Where[] {
  const { root } = file
  if (root === undefined) return []
  const lines = codeLines(file)
  return declaredFunctions(file).map(({ name, fn, exported }) => {
    const size = linesWithin(file, fn, lines)
    return { root, path: file.path, line: lineAt(file, fn.getStart(file.tree)), name, exported, size, print: size >= COPIED_FROM ? fingerprint(file, fn) : '' }
  })
}

/** Every function the placed files declare at their top level, with where it is and, when it is long enough to be a copy, its fingerprint. */
export function declaredWhere(files: Placed<Parsed>[]): Where[] {
  return files.flatMap(declarationsOf)
}

function byPlace(a: Where, b: Where): number {
  return ORDER.indexOf(a.root) - ORDER.indexOf(b.root) || a.path.localeCompare(b.path) || a.line - b.line
}

function groupBy(items: Where[], key: (item: Where) => string): Where[][] {
  const groups = new Map<string, Where[]>()
  for (const item of items) groups.set(key(item), [...(groups.get(key(item)) ?? []), item])
  return [...groups.values()].map((group) => group.sort(byPlace))
}

/** Each copy after the first one of a group, with where the first one is. */
function againstFirst(group: Where[], keep: (copy: Where, first: Where) => boolean, say: (copy: Where, first: Where) => string): Offender[] {
  const [first, ...copies] = group
  if (first === undefined) return []
  return copies.filter((copy) => keep(copy, first)).map((copy) => ({ path: copy.path, line: copy.line, found: say(copy, first) }))
}

export const NAME_IS_IN_ONE_ROOT: Rule<Placed<Parsed>[]> = {
  sentence: 'A function, hook or component that both apps need is in shared once: no two roots export the same name.',
  find: (files) => groupBy(declaredWhere(files).filter((declared) => declared.exported), (declared) => declared.name).flatMap((group) => againstFirst(
    group,
    (copy, first) => copy.root !== first.root,
    (copy, first) => `${copy.name} is also exported at ${first.path}:${first.line}`,
  )),
}

export const BODY_EXISTS_ONCE: Rule<Placed<Parsed>[]> = {
  sentence: `A function of ${COPIED_FROM} lines or more exists once: the same body, whatever its variables are called, is shared.`,
  find: (files) => groupBy(declaredWhere(files).filter((declared) => declared.print !== ''), (declared) => declared.print).flatMap((group) => againstFirst(
    group,
    () => true,
    (copy, first) => `${copy.name} has the body of ${first.name} at ${first.path}:${first.line}`,
  )),
}
