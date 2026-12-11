import type { Entry, Held, Live, LiveLine } from './live'

/** How many entries the page keeps: `slice` counts from the end when it is given a negative number, so this is the newest 2000 and the oldest are dropped. */
const NEWEST_KEPT = -2000

const lineEntry = (line: LiveLine): Entry => ({ kind: 'line', id: line.id, line })

/** The one entry that says how many lines the server let go, when it says it let some go. The cursor of the answer that says it tells it from another. */
const letGo = (answer: Live): Entry[] => (answer.missed > 0 ? [{ kind: 'let-go', id: `let-go:${answer.cursor}`, count: answer.missed }] : [])

/** What the page holds after `answer` was added to the entries it held: the lines it did not hold yet, after the note of what was let go, newest 2000. */
function held(answer: Live, before: readonly Entry[]): Held {
  const known = new Set(before.map((entry) => entry.id))
  const added = [...letGo(answer), ...answer.lines.filter((line) => !known.has(line.id)).map(lineEntry)]
  return {
    day: answer.day,
    cursor: answer.cursor,
    running: answer.running,
    problems: answer.problems,
    entries: [...before, ...added].slice(NEWEST_KEPT),
  }
}

/** The log as the first read of a day, or a read with no `after`, gives it: the answer's lines and nothing before them. */
export const fresh = (answer: Live): Held => held(answer, [])

/** The log with an answer that came after its cursor added to it. */
export const continued = (before: Held, answer: Live): Held => held(answer, before.entries)
