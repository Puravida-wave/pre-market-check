/** One place where a rule is broken: the file, the line and what was found there. */
export interface Offender {
  path: string
  line: number
  found: string
}

/** A rule is one sentence and a way to find where it is broken in its input (a file, or all the files). */
export interface Rule<Input> {
  sentence: string
  find: (input: Input) => Offender[]
}

/** The line a failure shows: `path:line  the rule's sentence  (what was found)`. */
export function show(sentence: string, offender: Offender): string {
  return `${offender.path}:${offender.line}  ${sentence}  (${offender.found})`
}

/** An exception ends with who allowed it and when: `by Ada Lovelace on 2026-12-08`. Not a team, not an agent, not a day that is not one. */
const ALLOWED_BY = /\bby ([A-Z][\w.'-]+(?: [A-Z][\w.'-]+)*) on (\d{4}-\d{2}-\d{2})$/
const NOT_A_PERSON = ['Team', 'Desk', 'Everyone', 'Someone', 'Nobody', 'Unknown', 'Tbd', 'Claude', 'Agent', 'Assistant', 'Bot', 'Ai', 'Me', 'Admin']

function isADay(day: string): boolean {
  const date = new Date(`${day}T00:00:00Z`)
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === day
}

/** Whether a reason says in three words or more why, and ends in `by <a person's name> on <a day>`. */
export function allowedByAPerson(reason: string): boolean {
  const found = ALLOWED_BY.exec(reason)
  if (found === null) return false
  const [, who = '', day = ''] = found
  return !who.split(' ').some((word) => NOT_A_PERSON.includes(word)) && isADay(day) && reason.slice(0, found.index).trim().split(/\s+/).length >= 3
}

/** The exceptions of a rule test: each is `path: reason, by Name on YYYY-MM-DD`, and the reason is never empty. Returns the paths. */
export function exceptionPaths(exceptions: readonly string[]): string[] {
  return exceptions.map((entry) => {
    const at = entry.indexOf(': ')
    if (at < 1 || entry.slice(0, at).trim() === '' || !allowedByAPerson(entry.slice(at + 2))) {
      throw new Error(`The exception "${entry}" must read "path: the reason in three words or more, by Name on YYYY-MM-DD": a named person and a day.`)
    }
    return entry.slice(0, at)
  })
}

/** Every place a rule is broken in these inputs, as failure lines, less the files that have an exception. */
export function offences<Input>(rule: Rule<Input>, inputs: Input[], exceptions: readonly string[] = []): string[] {
  const excused = new Set(exceptionPaths(exceptions))
  return inputs.flatMap((input) => rule.find(input))
    .filter((offender) => !excused.has(offender.path))
    .map((offender) => show(rule.sentence, offender))
}
