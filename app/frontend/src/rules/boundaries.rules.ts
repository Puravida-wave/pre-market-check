import { place, type Placed } from '@shared/rules/layout'
import type { Offender, Rule } from '@shared/rules/offence'
import type { Parsed } from '@shared/rules/syntax'
import { importsOf, type Import } from './modules'

/** Whether an import goes out of `src`: a relative path that climbs above it, or an alias that is followed by a `..`. */
function leavesSrc(found: Import): boolean {
  return found.target === null ? found.specifier.split('/').includes('..') : found.target.startsWith('../')
}

export const IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY: Rule<Parsed> = {
  sentence: 'An import that leaves src goes through an alias, @shared for the shared parts or @contract for the recorded answers: never a relative path.',
  find: (file) => importsOf(file).filter(leavesSrc).map((found): Offender => ({ path: file.path, line: found.line, found: found.specifier })),
}

/** The rules a single file of `src` is judged by, here and by the quality hook. */
export const BOUNDARY_RULES = [IMPORTS_LEAVE_SRC_BY_ALIAS_ONLY]

/**
 * The code that the nothing-twice rules of the shared parts compare: the shared parts, and the code of the App, which lies in no folder of the shared `src`
 * and is placed as the App's. Those rules keep the shared one of two copies, and so find the copy in the App.
 */
export function sharedAndApp(shared: Parsed[], app: Parsed[]): Placed<Parsed>[] {
  return [...shared.map((file) => place(file, 'shared')), ...app.map((file) => place(file, 'app'))]
}
