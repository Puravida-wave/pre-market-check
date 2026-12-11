// What GET /live answers, key for key as the server sends it (api/schema.d.ts: Live, Running, LiveLine). A test changes a part with a patch.
import type { Live, LiveLine, Running } from '../api/live'

/** A line the server gives: the step of a run that has begun, with its time, no process and no name. */
export const aLiveLine = (line: Partial<LiveLine> = {}): LiveLine => ({
  id: 'line-1',
  at: '2026-11-04T07:50:01Z',
  process: null,
  source: 'step',
  who: null,
  text: 'Read the data.',
  tone: 'info',
  ref: null,
  ...line,
})

/** A process that runs now: the checks, at step 3 of 6, started by Ana Ruiz, that nobody can stop from the page. */
export const aRunning = (running: Partial<Running> = {}): Running => ({
  process: 'p1',
  kind: 'checks',
  title: 'Run the checks',
  by: 'Ana Ruiz',
  started_at: '2026-11-04T07:50:00Z',
  seconds: 3,
  step: { number: 3, of: 6, name: 'Check the clocks' },
  sentence: 'Step 3 of 6 is running: Check the clocks.',
  can_stop: false,
  ...running,
})

/** The answer of GET /live: nothing runs and nothing was said, until a test says so. */
export const aLive = (live: Partial<Live> = {}): Live => ({
  day: 'practice',
  cursor: 'c1',
  running: [],
  lines: [],
  missed: 0,
  problems: [],
  ...live,
})

/** The lines `from` to `to` of a run that prints a line each: `line-5`, "Printed line 5.", oldest first. */
export const printedLines = (from: number, to: number): LiveLine[] => (
  Array.from({ length: to - from + 1 }, (_, at) => aLiveLine({ id: `line-${from + at}`, source: 'output', process: 'p1', text: `Printed line ${from + at}.` }))
)

/** What the server answers for a cursor it does not know: a refusal with the code `bad_cursor`. */
export const badCursor = { status: 400, json: { error: { code: 'bad_cursor', message: 'That place in the log is not one the server holds.' } } }
