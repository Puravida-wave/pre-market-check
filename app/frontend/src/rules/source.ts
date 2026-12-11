import { readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import type { SourceFile } from '@shared/rules/file'
import { inFolder } from '@shared/rules/layout'

export type { SourceFile }
export { inFolder }

/** The folder `src` of this app, and the folder above it (`app/frontend`), where the build's own settings are. */
const SRC = fileURLToPath(new URL('../', import.meta.url))
const FRONTEND = fileURLToPath(new URL('../../', import.meta.url))

/**
 * The files a tool writes, not a person: the source rules do not read them, and no other file is left out. Each starts with the tool's own banner, so that
 * code written by hand cannot hide here (source.test.ts reads it).
 */
export const GENERATED_FILES: readonly string[] = ['api/schema.d.ts']

/** The files under a folder of `src`, by path from `src`. */
function walk(folder: string): string[] {
  return readdirSync(`${SRC}${folder}`, { withFileTypes: true }).flatMap((entry) => {
    const path = folder === '' ? entry.name : `${folder}/${entry.name}`
    return entry.isDirectory() ? walk(path) : [path]
  })
}

/** Every file of `src` whose name ends in one of these extensions, by path from `src`. */
export function readSources(extensions: readonly string[]): SourceFile[] {
  return walk('')
    .filter((path) => !GENERATED_FILES.includes(path))
    .filter((path) => extensions.some((extension) => path.endsWith(extension)))
    .sort()
    .map((path) => ({ path, text: readFileSync(`${SRC}${path}`, 'utf8') }))
}

/** Every file of `src`, whatever its ending: a rule that reads only some endings cannot see what hides in another. */
export function readEverySource(): SourceFile[] {
  return readSources([''])
}

/** A file of the app's own folder (`app/frontend`), by its path from there: the build's own settings are there, not in `src`. */
export function readFrontendFile(path: string): SourceFile {
  return { path, text: readFileSync(`${FRONTEND}${path}`, 'utf8') }
}

/** The harness that holds these rules: it runs only under the test runner and is never part of the page, so the rules of the page's code are not its. */
const HARNESS_FOLDER = 'rules'

/**
 * A test, or a helper that only tests use: a file ending `.test.ts(x)`, or any file under a folder named `test` (`src/test/`, `features/<area>/test/`). The
 * answers a feature's tests build, and the helpers that open its screens, live there and are never imported by the page. The harness folder is test code too.
 */
export function isTestCode(path: string): boolean {
  return /\.test\.tsx?$/.test(path) || inTestFolder(path) || inFolder(path, HARNESS_FOLDER)
}

/** Whether an import reaches test code: it names a module with no extension, `features/a/test/answers`. */
export const isTestModule = (target: string): boolean => isTestCode(`${target}.ts`)

/** A path with a folder named `test` in it, with or without its extension: `test/open`, `features/a/test/answers.ts`. */
export function inTestFolder(path: string): boolean {
  return path.split('/').slice(0, -1).includes('test')
}

/** A file of the screens that draws them: a `.tsx` file that is not test code. */
export function isComponentFile(path: string): boolean {
  return path.endsWith('.tsx') && !isTestCode(path)
}
