import { formatUtc } from '@shared/lib/format'
import type { DetailField } from '../../components/DetailFields'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { endedWords, lineWords, ranWords, refusalWords } from './terminalWords'
import type { LineRan, TypedLine } from './types'
import type { Entry } from './useSession'

const GUARD_SENTENCE = "The guard's sentence"
const WHAT_HAPPENED = 'What happened'

/** What the desk log says of a line typed earlier, field by field: who, when, what the guard did, and how it ended or why it was refused. */
export function earlierFields(typed: TypedLine): DetailField[] {
  const at = formatUtc(typed.at)
  const known: DetailField[] = [
    { label: 'Line', words: lineWords(typed) },
    { label: 'Typed by', words: typed.by === null ? NOT_RECORDED : typed.by },
    { label: 'When', words: at === '' ? NOT_RECORDED : at },
    { label: 'What the guard did', words: typed.allowed ? 'Let it through' : 'Refused it' },
  ]
  return typed.allowed
    ? [...known, { label: 'How it ended', words: ranWords(typed.exit, typed.seconds) }]
    : [...known, { label: GUARD_SENTENCE, words: refusalWords(typed) }]
}

/** What was printed of a line that ran: all of it, only its end when the server cut it, or nothing. */
export function printedWords(ran: Pick<LineRan, 'output' | 'truncated'>): string {
  if (ran.output === '') return 'Nothing'
  return ran.truncated ? 'Only its end: the command printed more than this' : 'All of it'
}

/** How a line run in this panel came out, field by field: the server's own sentence for a line it refused or could not be reached for, word for word. */
export function sessionFields(entry: Entry): DetailField[] {
  const line: DetailField = { label: 'Line', words: entry.line }
  if (entry.how === 'refused') {
    return [line, { label: WHAT_HAPPENED, words: 'The guard refused it' }, { label: GUARD_SENTENCE, words: entry.sentence }]
  }
  if (entry.how === 'lost') {
    return [line, { label: WHAT_HAPPENED, words: 'Not known whether it ran' }, { label: 'What the page was told', words: entry.sentence }]
  }
  const { ran } = entry
  return [
    line,
    { label: WHAT_HAPPENED, words: 'It ran' },
    { label: 'How it ended', words: endedWords(ran) },
    { label: 'What it printed', words: printedWords(ran) },
    ...(typeof ran.cost_usd === 'string' ? [{ label: 'Cost', words: `${ran.cost_usd}, as Claude Code estimates it` }] : []),
    { label: 'Process', words: `${ran.process}, in the Processes panel` },
  ]
}
