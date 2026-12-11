import { hhmm } from '@shared/lib/clock'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { reasonsFor, sentencesFor, unplaced, type Problem } from '../../lib/problems'
import type { ClaudeQuestions, LineRan, Terminal, TypedLine } from './types'

const JOINED = ' · '

/** What is said when a question to Claude cannot be asked and the server gave no sentence for it. */
export const NOT_ASKABLE = 'A question to Claude cannot be asked now, and the server did not say why.'

/** The server sends no exit code for a line that outlived its kill: that is not a 0, and it is said as it is. */
const OUTLIVED = 'no exit code: it outlived the kill'

/** How a line typed earlier ended, as the desk log has it: its exit code and its seconds, each said as not recorded when the log has none. */
export function ranWords(exit: number | null, seconds: number | null): string {
  return [exit === null ? `exit ${NOT_RECORDED}` : `exit ${exit}`, seconds === null ? `how long ${NOT_RECORDED}` : `${seconds} s`].join(JOINED)
}

/** How a line run in the panel ended, as the server answered it. */
export function endedWords({ exit, seconds }: Pick<LineRan, 'exit' | 'seconds'>): string {
  return [exit === null ? OUTLIVED : `exit ${exit}`, `${seconds} s`].join(JOINED)
}

/** What the desk log says of a line typed earlier besides the line: who typed it, when, and for a line that ran, how it ended. */
export function typedWords(typed: TypedLine): string {
  const at = hhmm(typed.at)
  const who = typed.by === null ? `who ${NOT_RECORDED}` : typed.by
  const when = at === '' ? `when ${NOT_RECORDED}` : at
  return (typed.allowed ? [who, when, ranWords(typed.exit, typed.seconds)] : [who, when]).join(JOINED)
}

/** What the guard said of a line it refused, as the log has it, or that the log did not record it: never a bare refusal. */
export const refusalWords = (typed: TypedLine): string => (typed.sentence === null ? `The guard's sentence is ${NOT_RECORDED}.` : typed.sentence)

/** The line of a line typed earlier, or that the log did not record it. */
export const lineWords = (typed: TypedLine): string => (typed.line === null ? `line ${NOT_RECORDED}` : typed.line)

/** What is said of a part the server could not read: the part by name, then the server's own sentence for it, one line for each sentence. */
export const unreadWords = (what: string, part: string, problems: readonly Problem[]): string[] => (
  reasonsFor(part, problems).map((sentence) => `${what} could not be read: ${sentence}`)
)

/** The runner's sentence when a question to Claude cannot be asked now, or that it gave none; nothing when a question can be asked. */
export const claudeWords = (claude: ClaudeQuestions): string[] => (claude.available ? [] : [claude.sentence === null ? NOT_ASKABLE : claude.sentence])

const LOG_WORDS = 'The lines typed earlier'
const CLAUDE_WORDS = 'Whether a question to Claude can be asked'

/**
 * What stands above the Terminal's lines when something is missing: for each part the server could not read, its sentence; for a part it read in part,
 * the sentence it gave; and the runner's own sentence when a question to Claude cannot be asked. A sentence of a part this panel does not show still
 * reaches the person.
 */
export function notesOf({ history, claude, problems }: Terminal): string[] {
  return [
    ...(history === null ? unreadWords(LOG_WORDS, 'history', problems) : sentencesFor('history', problems)),
    ...(claude === null ? unreadWords(CLAUDE_WORDS, 'claude', problems) : [...sentencesFor('claude', problems), ...claudeWords(claude)]),
    ...unplaced(problems, ['history', 'claude']).map((problem) => problem.sentence),
  ]
}
