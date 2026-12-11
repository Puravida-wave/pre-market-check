// The answers recorded from the App by the backend's capture (app/backend/tests/capture), one file for one answer, in app/contract/real/.
// Nothing in real/ is written by hand and nothing here is made up: an answer nobody recorded is an error that names it and the command
// that records the App's answers again.
import { isRecord } from './theirs'

const METHODS = ['GET', 'POST', 'PUT'] as const
type Method = (typeof METHODS)[number]

/** One recorded answer: what was asked, what was sent with it, and what the server answered. */
export interface Recorded {
  /** The file's name without `.json`: the moment, a dot, and what was asked (`to-decide.morning`). */
  name: string
  /** The moment of the morning the answer was recorded at: `nothing-ran`, `to-decide`. */
  moment: string
  method: Method
  /** The address as it was asked, with its query. */
  path: string
  status: number
  /** The body of a change, exactly as it was sent. Undefined for a GET. */
  sent: unknown
  /** The server's answer, as JSON. */
  answer: unknown
}

/** What every GET of a day's screens asks for. A moment that holds them all can stand behind a whole page. */
const A_WHOLE_PAGE = [
  'meta', 'version', 'morning', 'overview', 'board', 'feedback', 'logs', 'history', 'agents', 'pipeline', 'controls', 'evals', 'scheduler', 'processes',
]

/** The command that records the App's answers again, from the repo's root. */
export const COMMAND = 'cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests:../..:../../tests python3 -m capture'

const notRecorded = (what: string): Error => new Error(`${what} Record the App's answers again: ${COMMAND}`)

function read(file: string, value: unknown): Recorded {
  const name = file.replace(/^.*\//, '').replace(/\.json$/, '')
  const method = isRecord(value) ? METHODS.find((known) => known === value.method) : undefined
  if (!isRecord(value) || method === undefined || typeof value.path !== 'string' || typeof value.status !== 'number' || !('answer' in value)) {
    throw notRecorded(`real/${name}.json is not a recorded answer.`)
  }
  return { name, moment: name.slice(0, name.indexOf('.')), method, path: value.path, status: value.status, sent: value.sent, answer: value.answer }
}

const FILES = import.meta.glob<unknown>('@contract/real/*.json', { eager: true, import: 'default' })
const ALL: readonly Recorded[] = Object.entries(FILES).map(([file, value]) => read(file, value)).sort((a, b) => a.name.localeCompare(b.name))

/** Every recorded answer, by name. */
export const everyRecorded = (): readonly Recorded[] => ALL

/** The recorded answer of this name. One that is not there is an error: a test never goes on with an answer nobody recorded. */
export function recorded(name: string): Recorded {
  const found = ALL.find((one) => one.name === name)
  if (found === undefined) throw notRecorded(`There is no recorded answer called ${name}.`)
  return found
}

/** The JSON object a recorded answer holds. */
export function answerOf(name: string): Record<string, unknown> {
  const { answer } = recorded(name)
  if (!isRecord(answer)) throw notRecorded(`The recorded answer ${name} is not a JSON object.`)
  return answer
}

/** The same moment, when at least one answer was recorded at it. A moment nobody recorded is an error. */
export function aMoment(moment: string): string {
  if (!ALL.some((one) => one.moment === moment)) throw notRecorded(`Nothing was recorded at a moment called ${moment}.`)
  return moment
}

/** The recorded answers the server refused: each holds `{"error": {"code", "message"}}`. */
export const refusals = (): Recorded[] => ALL.filter((one) => one.status >= 400)

/** The moments that hold every answer a page reads for a day, so a screen can be opened on them. */
export function wholeMoments(): string[] {
  const names = new Set(ALL.map((one) => one.name))
  return [...new Set(ALL.map((one) => one.moment))].filter((moment) => A_WHOLE_PAGE.every((what) => names.has(`${moment}.${what}`)))
}
