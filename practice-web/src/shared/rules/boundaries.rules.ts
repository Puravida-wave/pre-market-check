import { declarationsOf } from './css'
import type { SourceFile } from './file'
import type { Placed, Root } from './layout'
import { rootOfTarget } from './layout'
import { importsOf } from './modules'
import type { Offender, Rule } from './offence'
import type { Parsed } from './syntax'

/** The places a file of each root may import from. */
const MAY_IMPORT: Readonly<Record<Root, readonly Root[]>> = {
  shared: ['shared'],
  practice: ['practice', 'shared'],
  app: ['app', 'shared'],
}

export const APPS_SHARE_AND_NEVER_CROSS: Rule<Placed<Parsed>> = {
  sentence: 'Practice imports from shared and never from the App (app/), and shared imports from neither Practice nor the App.',
  find: (file) => {
    const own = file.root
    if (own === undefined) return []
    return importsOf(file).flatMap((found) => {
      const theirs = found.target === null ? undefined : rootOfTarget(found.target)
      if (theirs === undefined || MAY_IMPORT[own].includes(theirs)) return []
      return [{ path: file.path, line: found.line, found: `${own} imports ${theirs}: ${found.specifier}` }]
    })
  },
}

/** How many files lie under each entry of `src` (a folder, or a file of `src` itself) that is in no place. */
function outsideByEntry(files: Placed[]): Map<string, number> {
  const counts = new Map<string, number>()
  for (const file of files.filter((placed) => placed.root === undefined)) {
    const entry = file.path.split('/')[0] ?? file.path
    counts.set(entry, (counts.get(entry) ?? 0) + 1)
  }
  return counts
}

export const EVERY_FILE_HAS_A_PLACE: Rule<Placed[]> = {
  sentence: 'Every file of src lies in shared or practice: nothing is left outside them.',
  find: (files) => [...outsideByEntry(files)]
    .map(([entry, count]): Offender => ({ path: entry, line: 1, found: `${count} file${count === 1 ? '' : 's'} in no place` })),
}

export const NO_STYLE_FOR_THE_APP: Rule<SourceFile> = {
  sentence: "No style sheet of Practice or the shared parts is for the App: none has a selector that names data-app, which only the App's own page sets.",
  find: (file) => {
    const named = declarationsOf(file).filter((declaration) => /\[data-app\b/.test(declaration.selector))
    const first = named.filter((declaration, at) => named.findIndex((other) => other.selector === declaration.selector) === at)
    return first.map((declaration): Offender => ({ path: file.path, line: declaration.line, found: declaration.selector }))
  },
}
