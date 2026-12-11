// What the contract says each screen shows (docs/dashboard/contract.md, "The screens"), as places in the server's answers. A test opens a screen on a recorded
// moment and looks for every text found at these places. The facts are read from the recorded answers: none is written here, only where to find them.
import { plain } from './page'
import { textsAt } from './pick'
import { recorded } from './recorded'

/** One place: the answer a screen reads (`overview` is GET /overview) and the path of a text in it. */
interface Place {
  answer: string
  path: string
  /** A text of several lines that the page shows line by line, a heading without its `#`. */
  byLine?: boolean
}

const places = (answer: string, ...paths: string[]): Place[] => paths.map((path) => ({ answer, path }))

/**
 * For each screen, by what stands after the `#`: where its facts are, the answer it opens on first. A path that holds nothing at a moment (a list that
 * is empty, a part that is null) asks for nothing. A fact a screen shows only in a dialog is not here: the screen as it opens is what is counted
 * (the checks behind a market, and every blocker after its first, are in its panel). Two screens show less than their answer holds, by the contract: Today
 * says of each market its first blocker, its owner and its next step (`blockers[0]`), the rest being a press away in the market's panel; and To decide
 * shows what still waits, `waiting`, so a draft that was decided is no longer there. Of the screens that read a run, Sources and Logs have nothing to
 * show before one ran.
 */
export const SHOWN: Readonly<Record<string, readonly Place[]>> = {
  today: [
    ...places(
      'board', 'error.message', 'answer', 'markets[].name', 'markets[].blockers[0].text', 'markets[].blockers[0].owner', 'markets[].blockers[0].next_step',
      'problems[].sentence',
    ),
    ...places('overview', 'clock.markets[].sentence', 'problems[].sentence'),
  ],
  'to-decide': places('morning', 'morning.waiting.drafts[]', 'morning.waiting.explanations[]', 'problems[].sentence'),
  run: [
    ...places('pipeline', 'where', 'one_line', 'blocks[].name', 'steps[].name', 'steps[].summary', 'history[].run_id'),
    ...places('logs', 'agent_runs[].models[]'),
    ...places(
      'agents', 'sentence', 'agents[].name', 'agents[].does', 'agents[].model', 'agents[].tools', 'agents[].skills[]', 'agents[].last.text',
      'agents[].checks[].name', 'hooks[].file', 'hooks[].event', 'problems[].sentence',
    ),
    ...places('scheduler', 'jobs[].name', 'jobs[].at', 'jobs[].max_budget_usd', 'timezone', 'next[0].local'),
  ],
  record: places(
    'feedback', 'drafts[].draft', 'drafts[].by', 'drafts[].note', 'explanations[].item_id', 'explanations[].by', 'explanations[].note',
    'hold_or_trade[].market', 'hold_or_trade[].by', 'notes[].about.id', 'notes[].text', 'notes[].by', 'memory.issues[].text',
    'memory.issues[].approved_by', 'memory.issues[].source.file', 'problems[].sentence',
  ),
  sources: places('pipeline', 'files[].file', 'files[].read_as', 'files[].as_of', 'files[].fingerprint'),
  logs: places('logs', 'timeline[].text', 'timeline[].step.name', 'timeline[].result', 'timeline[].reference', 'problems[].sentence'),
  evals: places('evals', 'number_check.sentence', 'cases[].day', 'cases[].about', 'score.lines[].label', 'problems[].sentence'),
  settings: [
    ...places(
      'controls', 'limits[].label', 'limits[].set_by', 'limits[].why', 'roles{}.label', 'people[].name', 'run_limits.model', 'harness[].holds',
      'harness[].sentence', 'agent_stage.reason', 'spend.usage.sentence', 'spend.budget_per_run_usd', 'spend.total_usd', 'spend.last.cost_usd',
      'problems[].sentence',
    ),
    ...places('meta', 'days[].name', 'days[].about'),
  ],
}

const noPlace = (screen: string): Error => new Error(`No place is named for a screen called ${screen}.`)

/** The places a screen's facts are read from. A screen the contract names no place for is an error, never a screen with nothing to show. */
function placesOf(screen: string): readonly Place[] {
  const found = SHOWN[screen]
  if (found === undefined) throw noPlace(screen)
  return found
}

/** The answer a screen opens on, which its facts are read from first: `board` for Today. */
export function readBy(screen: string): string {
  const [first] = placesOf(screen)
  if (first === undefined) throw noPlace(screen)
  return first.answer
}

/** A text of several lines as a page shows it: line by line, a heading without its `#`, no empty line. */
const linesOf = (text: string): string[] => text.split('\n').map((line) => plain(line.replace(/^#+\s*/, ''))).filter((line) => line !== '')

/** Every text a screen must show at a moment, read from the answers recorded then. */
export function factsOf(screen: string, moment: string): string[] {
  const found = placesOf(screen).flatMap((place) => {
    const texts = textsAt(recorded(`${moment}.${place.answer}`).answer, place.path)
    return place.byLine ? texts.flatMap(linesOf) : texts
  })
  return [...new Set(found)]
}
