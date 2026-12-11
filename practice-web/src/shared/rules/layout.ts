import type { SourceFile } from './file'

/**
 * The places code lies in: the two folders of `src` that Practice is built from, and the App, whose code is outside this `src` (app/frontend/src) and is
 * placed by the rules of the App, which read it. The App imports the shared parts and never Practice; Practice and the shared parts never import the App.
 */
export type Root = 'shared' | 'practice' | 'app'

/** The places that are a folder of `src`, each the folder that has its name (docs/dashboard/contract.md, One source of truth). This table says so. */
const ROOTS: readonly Root[] = ['shared', 'practice']

/** The folder of the App as an import written in a file of `src` reaches it: `src` is two folders below the repository (practice-web/src). */
export const APP_FOLDER = '../../app'

/** The folder of the design system, and the one file in it that holds the tokens. */
export const DESIGN_FOLDER = 'shared/design'
export const TOKENS_FILE = `${DESIGN_FOLDER}/tokens.css`

/** The folders whose exported components and hooks each need a sample. */
export const SAMPLED_FOLDERS: readonly string[] = ['shared/ui', 'shared/components', 'shared/hooks']

/** A file with the place it lies in: undefined when it lies in none of them. */
export type Placed<File extends SourceFile = SourceFile> = File & { root: Root | undefined }

export function inFolder(path: string, folder: string): boolean {
  return path.startsWith(`${folder}/`)
}

/** The place a path lies in: its first folder, when that is one of the two. A folder of the same name deeper down does not count. */
export function rootOf(path: string): Root | undefined {
  return ROOTS.find((root) => inFolder(path, root))
}

/** The place an import points to, by its target counted from `src`: a path in the folder of the App is the App's, any other way out of `src` is no place. */
export function rootOfTarget(target: string): Root | undefined {
  return target === APP_FOLDER || inFolder(target, APP_FOLDER) ? 'app' : rootOf(target)
}

/** A file in its place: where its path lies, or where its reader says (the App's rules place the files of the App, which lie in no folder of `src`). */
export function place<File extends SourceFile>(file: File, root: Root | undefined = rootOf(file.path)): Placed<File> {
  return { ...file, root }
}
