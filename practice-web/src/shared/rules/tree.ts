import { readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import type { SourceFile } from './file'
import { place, type Placed } from './layout'
import { parse, type Parsed } from './syntax'

/** The folder `src`, found when it is asked for: a test that draws a page has no file address to start from. */
const root = (): string => fileURLToPath(new URL('../../', import.meta.url))

/** The folders whose code is only for tests and for these rules: when they are the top folder of an app (`practice/test`, `shared/rules`, `test`). */
const TEST_FOLDERS = ['test', 'contract', 'rules']
/** The folders of `src` that hold an app or what the apps share, so that the folder under them is the top one. */
const APP_FOLDERS = ['shared', 'practice']

/** The files under a folder, by path from `base` (a folder of `src`, or `src` itself when it is empty). */
function walk(base: string, folder: string): string[] {
  return readdirSync(`${root()}${base}${folder}`, { withFileTypes: true }).flatMap((entry) => {
    const path = folder === '' ? entry.name : `${folder}/${entry.name}`
    return entry.isDirectory() ? walk(base, path) : [path]
  })
}

/** Every file under `src/<base>` (all of `src` when base is empty) whose name ends in one of these extensions, by path from there. */
export function readTree(extensions: readonly string[], base = ''): SourceFile[] {
  const from = base === '' ? '' : `${base}/`
  return walk(from, '')
    .filter((path) => extensions.some((extension) => path.endsWith(extension)))
    .sort()
    .map((path) => ({ path, text: readFileSync(`${root()}${from}${path}`, 'utf8') }))
}

/** Every file under `src/<base>` whatever its ending: a rule that reads only some endings cannot see what hides in another. */
export function readEveryFile(base = ''): SourceFile[] {
  return readTree([''], base)   // every path ends with nothing
}

/** Every `.ts` and `.tsx` file of `src`, read by the compiler and placed in shared or practice. */
export function readParsed(): Placed<Parsed>[] {
  return readTree(['.ts', '.tsx']).map((file) => place(parse(file)))
}

/** A test, or a helper that only tests and these rules use: a file ending `.test.ts(x)`, or one in a top folder of test code (not any folder of that name). */
export function isTestCode(path: string): boolean {
  const [first = '', second = ''] = path.split('/').slice(0, -1)
  const top = APP_FOLDERS.includes(first) ? second : first
  return /\.test\.tsx?$/.test(path) || TEST_FOLDERS.includes(top)
}

export function isSample(path: string): boolean {
  return path.endsWith('.sample.tsx')
}

/** What the apps ship: not a test, a helper of tests, or a sample. */
export function isProductCode(path: string): boolean {
  return !isTestCode(path) && !isSample(path)
}
