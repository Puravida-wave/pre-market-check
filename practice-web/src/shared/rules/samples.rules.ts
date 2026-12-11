import { posix } from 'node:path'
import ts from 'typescript'
import { declaredFunctions, exportedComponents } from './components'
import { SAMPLED_FOLDERS, inFolder, rootOf, type Placed } from './layout'
import { importsOf, type Import } from './modules'
import type { Offender, Rule } from './offence'
import { calleeName, nodesOf, nodesUnder, offenderAt, type Parsed } from './syntax'
import { isProductCode, isSample } from './tree'

const HOOK = /^use[A-Z]/
const RENDERERS = ['render', 'renderHook', 'renderToString', 'renderToStaticMarkup']

/** The component or hook a shared file exports. */
interface Part {
  name: string
  fn: ts.FunctionLikeDeclaration
}

function partsOf(file: Parsed): Part[] {
  const hooks = declaredFunctions(file).filter((declared) => declared.exported && HOOK.test(declared.name))
  return [...exportedComponents(file), ...hooks]
}

/** The sample of a part lies beside the file that exports it, and is named for the part. */
export function samplePath(file: string, name: string): string {
  return posix.join(posix.dirname(file), `${name}.sample.tsx`)
}

/** The shared files whose components and hooks each need a sample. */
export function sampledFiles(files: Placed<Parsed>[]): Placed<Parsed>[] {
  return files.filter((file) => isProductCode(file.path) && SAMPLED_FOLDERS.some((folder) => inFolder(file.path, folder)))
}

export const EVERY_SHARED_PART_HAS_A_SAMPLE: Rule<Placed<Parsed>[]> = {
  sentence: 'Every component and hook of shared has a sample beside it: a file named for it, ending in .sample.tsx.',
  find: (files) => {
    const paths = new Set(files.map((file) => file.path))
    return sampledFiles(files).flatMap((file) => partsOf(file)
      .filter((part) => !paths.has(samplePath(file.path, part.name)))
      .map((part) => offenderAt(file, part.fn, `${part.name} has no ${posix.basename(samplePath(file.path, part.name))}`)))
  },
}

function rendersOneOf(test: Parsed, names: readonly string[]): boolean {
  return nodesOf(test).some((node) => ts.isCallExpression(node) && RENDERERS.includes(calleeName(node))
    && node.arguments.some((argument) => nodesUnder(argument).some((inner) => ts.isIdentifier(inner) && names.includes(inner.text))))
}

function rendersSample(test: Parsed, sample: Parsed): boolean {
  const target = sample.path.replace(/\.tsx$/, '')
  return importsOf(test).some((found) => found.target === target && rendersOneOf(test, found.bound))
}

export const EVERY_SAMPLE_IS_RENDERED: Rule<Placed<Parsed>[]> = {
  sentence: 'A sample is run: a test imports it and renders it.',
  find: (files) => {
    const tests = files.filter((file) => /\.test\.tsx?$/.test(file.path))
    return files.filter((file) => isSample(file.path)).flatMap((sample): Offender[] => (
      tests.some((test) => rendersSample(test, sample)) ? [] : [{ path: sample.path, line: 1, found: 'no test imports it and renders it' }]
    ))
  },
}

function reachesOutside(found: Import): string | undefined {
  if (found.target === null) return found.specifier === 'react' || found.specifier.startsWith('react/') ? undefined : `imports the package ${found.specifier}`
  return rootOf(found.target) === 'shared' ? undefined : `imports ${found.specifier}, which is not shared`
}

/** A sample that lies in no place is out of place before it imports anything: EVERY_FILE_HAS_A_PLACE says so, and this rule leaves it alone. */
export const SAMPLE_IMPORTS_SHARED_AND_REACT: Rule<Placed<Parsed>> = {
  sentence: 'A sample imports from shared and from react only: what a person copies must stand on its own.',
  find: (file) => !isSample(file.path) || file.root === undefined ? [] : importsOf(file).flatMap((found) => {
    const outside = reachesOutside(found)
    return outside === undefined ? [] : [{ path: file.path, line: found.line, found: outside }]
  }),
}
