import { exportedComponents } from '@shared/rules/components'
import { importsOf, type Import } from './modules'
import type { Rule } from '@shared/rules/offence'
import { inFolder, isTestCode, isTestModule } from './source'
import { offenderAt, type Parsed } from '@shared/rules/syntax'

/** The folders of `src` that the lowest layers (the client of the server and its reads, the small helpers) may not reach into. */
const HIGHER_FOLDERS = ['app', 'features', 'components']

function importerIn(file: Parsed, ...folders: string[]): boolean {
  return folders.some((folder) => inFolder(file.path, folder))
}

function targetIn(target: Import['target'], ...folders: string[]): boolean {
  return target !== null && folders.some((folder) => inFolder(target, folder) || target === folder)
}

/** The features every screen may use: they hold what is shared between screens (the file viewer, the tools that start a run, who is at the desk). */
const SHARED_FEATURES: readonly string[] = ['file', 'tools', 'who']

/** The feature a path of `src` belongs to: `evals` for `features/evals/EvalsScreen`. Nothing for a path outside `features/`. */
function featureOf(path: string | null): string | undefined {
  if (path === null || !inFolder(path, 'features')) return undefined
  return path.split('/')[1]
}

function offending(file: Parsed, wrong: (found: Import) => boolean, say: (found: Import) => string): ReturnType<Rule<Parsed>['find']> {
  return importsOf(file).filter(wrong).map((found) => ({ path: file.path, line: found.line, found: say(found) }))
}

const SHARED_WORDS = SHARED_FEATURES.map((name) => `features/${name}`).join(', ')

export const NO_SIBLING_SCREEN: Rule<Parsed> = {
  sentence: `A feature imports another feature only from the shared ones (${SHARED_WORDS}): what two screens share goes in components/ or lib/.`,
  find: (file) => {
    const own = featureOf(file.path)
    const other = (found: Import): boolean => {
      const theirs = featureOf(found.target)
      return own !== undefined && theirs !== undefined && theirs !== own && !SHARED_FEATURES.includes(theirs)
    }
    return offending(file, other, (found) => `${own} imports ${found.specifier}`)
  },
}

export const LOW_LAYERS_STAY_LOW: Rule<Parsed> = {
  sentence: 'api/ and lib/ never import from app/, features/ or components/: they are below them.',
  find: (file) => importerIn(file, 'api', 'lib')
    ? offending(file, (found) => targetIn(found.target, ...HIGHER_FOLDERS), (found) => `imports ${found.specifier}`)
    : [],
}

export const LIB_HAS_NO_COMPONENT: Rule<Parsed> = {
  sentence: 'lib/ exports no component: a component belongs in components/ or in its feature.',
  find: (file) => importerIn(file, 'lib') ? exportedComponents(file).map((component) => offenderAt(file, component.fn, `exports ${component.name}`)) : [],
}

export const NO_TEST_CODE_IN_THE_PAGE: Rule<Parsed> = {
  sentence: 'Nothing outside the tests imports from a test/ folder: the page ships without it.',
  find: (file) => {
    if (isTestCode(file.path)) return []
    return offending(file, (found) => found.target !== null && isTestModule(found.target), (found) => `imports ${found.specifier}`)
  },
}

export const IMPORT_RULES = [NO_SIBLING_SCREEN, LOW_LAYERS_STAY_LOW, LIB_HAS_NO_COMPONENT, NO_TEST_CODE_IN_THE_PAGE]
