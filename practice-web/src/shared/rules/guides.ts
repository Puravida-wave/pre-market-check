import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { posix } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { SourceFile } from './file'

/** A fenced block of a guide: the line of its opening fence, the language it names, and the lines inside. */
export interface Block {
  line: number
  language: string
  lines: string[]
}

/** What a guide's quote can read: a file of the repo by its path, or undefined when there is none. */
export type Repo = (path: string) => string | undefined

const OPENING = /^\s*(`{3,}|~{3,})\s*([\w+-]*)/

function closes(line: string, fence: string): boolean {
  const trimmed = line.trim()
  return trimmed.length >= fence.length && trimmed === fence[0]?.repeat(trimmed.length)
}

/** The fenced blocks of a markdown text, in order. A block that never closes runs to the end. */
export function blocksOf(text: string): Block[] {
  const blocks: Block[] = []
  let open: { fence: string; block: Block } | undefined
  text.split('\n').forEach((raw, index) => {
    const line = raw.replace(/\r$/, '')
    if (open === undefined) {
      const opening = OPENING.exec(line)
      if (opening?.[1] !== undefined) open = { fence: opening[1], block: { line: index + 1, language: opening[2] ?? '', lines: [] } }
    } else if (closes(line, open.fence)) {
      blocks.push(open.block)
      open = undefined
    } else {
      open.block.lines.push(line)
    }
  })
  return open === undefined ? blocks : [...blocks, open.block]
}

/** The folder of the repo, found when it is asked for. */
const repoRoot = (): string => fileURLToPath(new URL('../../../../', import.meta.url))

/**
 * The one folder whose pages this gate judges: the pages of the app. The workshop's exercise pages (docs/code-patterns.md, docs/app.md and the rest of docs/)
 * are kept apart from the app and are not judged by the app's rules: a block in them is a teaching sample, not a quote of the code.
 */
export const APP_GUIDES = 'docs/dashboard'

/** Every page of the app's folder, at any depth, by its path from the repo's root. `root` is the repo's folder, with its closing slash. */
export function readGuides(root: string = repoRoot()): SourceFile[] {
  const folder = `${root}${APP_GUIDES}/`
  return readdirSync(folder, { recursive: true, encoding: 'utf8' })
    .filter((name) => name.endsWith('.md'))
    .sort()
    .map((name) => ({ path: `${APP_GUIDES}/${name}`, text: readFileSync(`${folder}${name}`, 'utf8') }))
}

/** The folders this gate never reads, whoever asks for them: the answer keys, what the desk said of past drafts, and the finished workshop. */
const NEVER_READ = ['evals/golden/', 'evals/reference/', 'feedback/', 'docs/example-runs/', 'workshop/finished/']

/** A path the gate may read: inside the repo, written plainly (no `..`, no `./`), and in none of the folders it never reads. */
export function isSafePath(path: string): boolean {
  const lower = path.toLowerCase()
  return posix.normalize(path) === path && !path.startsWith('/') && !path.startsWith('../') && !NEVER_READ.some((folder) => lower.startsWith(folder))
}

/** The real reader of the repo. It answers undefined for a path that is not safe, as for one that is not there. */
export function readRepoFile(path: string): string | undefined {
  const full = `${repoRoot()}${path}`
  return isSafePath(path) && existsSync(full) ? readFileSync(full, 'utf8') : undefined
}
