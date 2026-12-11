import { isSafePath, blocksOf, type Block, type Repo } from './guides'
import type { SourceFile } from './file'
import type { Rule } from './offence'

/** A guide, and the reader of the files it may quote. */
export interface Guide {
  file: SourceFile
  repo: Repo
}

/** The one plain marker: the first line of a quoting block, `quoted: path/from/the/repo:first-last`. */
const MARKER = /^quoted: (\S+):(\d+)-(\d+)$/
const LONG_BLOCK = 8
const SHELL_LANGUAGES = ['', 'sh', 'bash', 'shell', 'zsh', 'console']
const COMMAND = /^(?:\$ )?(?:[A-Z_]+=\S+ )*(?:\.\/pm|python3|npm|npx|cd|git|gh|ruff|pip3?|curl|chmod|export|source|cp|mv|mkdir|ls|cat|echo|open|claude)\b/

/** Every line of a shell block starts a command (or goes on from the line before it, or is a comment): there is no output in it to quote. */
function isCommandBlock(block: Block): boolean {
  if (!SHELL_LANGUAGES.includes(block.language)) return false
  return block.lines.every((line, index) => {
    const goesOn = (block.lines[index - 1] ?? '').trimEnd().endsWith('\\')
    return line.trim() === '' || line.startsWith('#') || COMMAND.test(line) || goesOn
  })
}

function linesOfFile(text: string): string[] {
  return text.replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n')
}

/** What is wrong with a quote of lines `from` to `to` of a file, or undefined when the block is those lines. */
function wrongQuote(block: Block, path: string, from: number, to: number, repo: Repo): string | undefined {
  if (!isSafePath(path)) return `${path} is not a file this gate reads`
  const text = repo(path)
  if (text === undefined) return `${path} is not there`
  const real = linesOfFile(text)
  if (from < 1 || to < from || to > real.length) return `${path} has ${real.length} lines, and the block says ${from}-${to}`
  const quoted = block.lines.slice(1)
  const wanted = real.slice(from - 1, to)
  const at = Array.from({ length: Math.max(quoted.length, wanted.length) }, (_, index) => index).find((index) => quoted[index] !== wanted[index])
  return at === undefined ? undefined : `the block is not ${path}:${from}-${to}: line ${at + 2} of the block differs`
}

function problemWith(block: Block, repo: Repo): string | undefined {
  const marker = MARKER.exec(block.lines[0] ?? '')
  if (marker === null) {
    const isLong = block.lines.length > LONG_BLOCK
    return isLong && !isCommandBlock(block) ? `${block.lines.length} lines that quote no file` : undefined
  }
  return wrongQuote(block, marker[1] ?? '', Number(marker[2]), Number(marker[3]), repo)
}

export const LONG_BLOCK_QUOTES_A_FILE: Rule<Guide> = {
  sentence: `A code block of more than ${LONG_BLOCK} lines quotes a real file: its first line reads "quoted: path:first-last", `
    + 'and the rest is exactly those lines.',
  find: ({ file, repo }) => blocksOf(file.text).flatMap((block) => {
    const problem = problemWith(block, repo)
    return problem === undefined ? [] : [{ path: file.path, line: block.line, found: problem }]
  }),
}
