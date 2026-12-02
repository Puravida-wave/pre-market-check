import type { CheckItem, RunState, ScoreLine } from '../api/types'
import { hhmm } from '../chapters/clock'
import { capital } from '../lib/format'
import { itemOf } from './evidence'
import { cityOf, downServices, engineNamed, marketOfEngine, regionOfEngine } from './markets'
import { ATTENTION, GOOD, QUIET, capitalNumber, citeOfItem, numberWord, serviceWords } from './shared'
import { alertsOf } from './alerts'
import type { Facts, Happened, ItemCard, Note } from './types'

/** The lines of the scorer's text that begin with a dash: where the run missed, or where a line is out of date and not a miss. */
function scoreNotes(text: string | undefined): string[] {
  return (text ?? '').split('\n').filter((l) => /^\s+-\s/.test(l)).map((l) => l.replace(/^\s+-\s/, '').trim())
}

/** A note of the scorer that says the line is out of date, in the scorer's own words. */
const isOutOfDateNote = (note: string): boolean => /out of date, not a miss/i.test(note)

const lineLike = (lines: ScoreLine[], label: RegExp): ScoreLine | undefined => lines.find((l) => label.test(l.label))

function pathNote(run: RunState): Note[] {
  const checks = run.path?.checks ?? []
  if (!checks.length) return []
  const failed = checks.filter((c) => c.passed === false)
  const ordered = ['read_before_claiming', 'cite_in_order'].every((id) => checks.find((c) => c.id === id)?.passed === true)
  if (ordered) return [{ label: 'PATH', text: 'It read each file before quoting it, and ran the number check last.' }]
  return [{ label: 'PATH', text: failed.length ? `The path check flagged: ${failed.map((c) => c.label).join('; ')}.` : 'The path check has no clear pass for reading before quoting.' }]
}

/** A run that has the agent's findings: only that has something to score. */
const hasFindings = (run: RunState | null): boolean => (run?.findings?.findings.length ?? 0) > 0

/** Whether the run is scored for real: there is a scorecard, from a run that has the agent's findings, against an answer key a person wrote. Anything less is not a score. */
export const isScored = (run: RunState | null, keyExists: boolean): boolean => run?.scorecard != null && keyExists && hasFindings(run)

/** After Score: how many lines of the answer key the run matched, for the problem, the outcome and the owner. */
export function scoreResult(run: RunState | null, keyExists: boolean): Happened {
  if (!hasFindings(run)) return { todo: "Nothing to score yet: the full run hasn't finished." }
  if (!keyExists) return { todo: 'Nothing to score yet: write your answers in chapter 5 first.' }
  const lines = run?.scorecard?.lines ?? []
  const found = lineLike(lines, /^findings covered/i)
  const outcome = lineLike(lines, /^states right/i)
  const owner = lineLike(lines, /^owners right/i)
  if (!run || !found || !outcome || !owner) return { todo: 'Press Score first. It needs your answer key.' }
  // A line the scorer calls out of date is neither right nor missed: its finding was written before a setting moved.
  const stale = lineLike(lines, /^states out of date/i)
  const late = stale && stale.got > 0 ? stale : undefined
  const missedOutcomes = outcome.of - outcome.got - (late?.got ?? 0)
  const rows: [string, string, ScoreLine, boolean][] = [
    ['Found the problem', 'lines found', found, found.got === found.of],
    ['Right outcome', 'lines with the outcome you wrote', outcome, missedOutcomes === 0],
    ['Right owner', 'lines sent to the owner you wrote', owner, owner.got === owner.of],
  ]
  const full = rows.every(([, , , ok]) => ok) && !late
  const cards: ItemCard[] = rows.map(([title, what, l, ok], i) => ({
    key: title, chip: l.got === l.of ? GOOD(`${l.got} of ${l.of}`) : ok ? QUIET(`${l.got} of ${l.of}`) : ATTENTION(`${l.got} of ${l.of}`), title, text: `${l.got} of ${l.of} ${what}.`, cite: { text: `score · line ${i + 1}` },
  }))
  const notes = scoreNotes(run.scorecard?.text)
  const missed = notes.filter((n) => !isOutOfDateNote(n)).slice(0, 3)
  const behind = notes.filter(isOutOfDateNote)
  if (late) {
    const why = run.citation_check?.out_of_date?.settings.join('; ') || 'a setting moved'
    cards.push({ key: 'out-of-date', chip: QUIET('Out of date'), title: 'Out of date', text: `${late.got} of ${late.of} lines ${late.got === 1 ? 'is' : 'are'} out of date, because ${why}. Run the agents again to score ${late.got === 1 ? 'it' : 'them'}.`, cite: { text: 'score · out of date' } })
  }
  const parts = late ? [`${numberWord(late.got)} ${late.got === 1 ? 'is' : 'are'} out of date`, ...(missedOutcomes ? [`${numberWord(missedOutcomes)} ${missedOutcomes === 1 ? 'is' : 'are'} missed`] : [])] : []
  return {
    chip: full ? GOOD(`${found.got} of ${found.of}`) : rows.every(([, , , ok]) => ok) ? QUIET(`${found.got} of ${found.of}`) : ATTENTION(`${found.got} of ${found.of}`),
    headline: late ? `${capitalNumber(outcome.got)} of ${numberWord(outcome.of)} outcomes match, and ${parts.join(' and ')}` : full ? 'Every line in your answer key matched, owners included' : 'Some lines in your answer key did not match',
    cards,
    notes: [...pathNote(run), ...behind.map((n) => ({ label: 'NOTE' as const, text: `${capital(n)}.` })), ...(missed.length ? [{ label: 'NOTE' as const, text: `Where it missed: ${missed.join('; ')}.` }] : [])],
    inPlace: keyExists ? "it's scored against answers you wrote first." : undefined,
  }
}

/** What the engine says changed between the runs: `- \`10:ENG-003\`: not_yet_due -> discrepancy. Now: ...`. */
interface Change {
  itemId: string
  before: string
  after: string
}

function parseChanges(text: string | null): Change[] {
  return (text ?? '').split('\n').flatMap((line) => {
    const m = /^- `([^`]+)`: (\w+) -> (\w+)/.exec(line)
    return m ? [{ itemId: m[1]!, before: m[2]!, after: m[3]! }] : []
  })
}

const stateWords = (state: string): string => state.replace(/_/g, ' ')

/** After the later run: the item that went from not yet due to open, what it says now, and who owns it. */
/** The item that went from not yet due to open between the two runs, with what the later run says about it. */
interface Changed {
  item: CheckItem
  name: string
  before: string
  after: string
  blocking: boolean
  owner: string
}

export function changedFor(facts: Facts): Changed | null {
  const change = parseChanges(facts.run?.changes ?? null).find((c) => c.before === 'not_yet_due' && c.after !== 'not_yet_due' && c.itemId.startsWith('10:'))
  const item = change ? itemOf(facts.run, change.itemId) : undefined
  if (!change || !item) return null
  const route = item.route_hint ? `, ${stateWords(item.route_hint)}` : ''
  return { item, name: change.itemId.replace(/^[^:]+:/, ''), before: stateWords(change.before), after: stateWords(change.after), blocking: item.blocking === true, owner: `${item.owner ?? 'the desk'}${route}` }
}

/** After the later run: the item that went from not yet due to open, what it says now, and who owns it. */
export function changedResult(facts: Facts): Happened {
  const run = facts.run
  const changed = changedFor(facts)
  if (!run || !changed) {
    return run?.changes ? { chip: GOOD('Completed'), headline: `Nothing went from not yet due to open since ${facts.clock ?? 'the earlier run'}`, cards: [], notes: [] } : { todo: `Press Run at ${facts.taskClock} first.` }
  }
  const { item, name, blocking } = changed
  const engine = engineNamed(run, name)
  const market = marketOfEngine(run, engine)
  const service = downServices(engine)[0] ?? ''
  const alert = alertsOf(run).find((a) => a.name === name)
  const city = market?.mic ? cityOf(market.mic) : ''
  const down = alert ? `Down since ${hhmm(alert.at)}.` : `${capital(serviceWords(service))} down.`
  const opens = market?.open_utc && city ? ` ${city} opens at ${hhmm(market.open_utc)}.` : ''
  const router: ItemCard = {
    key: item.item_id, chip: blocking ? ATTENTION('Blocking') : QUIET(capital(stateWords(item.state))),
    title: `${regionOfEngine(engine)} engine ${serviceWords(service)}`.trim(),
    text: `${down}${opens} Nothing newer says it's running.`, cite: citeOfItem(item, 'iota_services.csv'),
  }
  const moved: ItemCard = {
    key: 'changed', chip: QUIET('Changed'), title: `What changed since ${facts.clock ?? 'the earlier run'}`,
    text: `Was ${changed.before}, now ${blocking ? 'blocking' : changed.after}. Owner: ${changed.owner}.`, cite: { text: `recheck · ${facts.taskClock}` },
  }
  return {
    chip: ATTENTION(blocking ? 'Blocking' : capital(stateWords(item.state))),
    headline: blocking ? `The ${serviceWords(service) || 'engine'} now blocks ${city || 'the market'}` : `The ${serviceWords(service) || 'engine'} is now ${stateWords(item.state)}`,
    cards: [router, moved],
    notes: [{ label: 'NOTE', text: 'Same evidence, later time, different answer. That is why every check knows the clock.' }],
  }
}

/** After Check the path: how many lines of the agent's own log passed, and which ones did not. */
export function pathResult(run: RunState | null): Happened {
  const path = run?.path
  if (!path) return { todo: 'Press Check the path first. It reads the agents’ log, so the full run must have finished.' }
  const failed = path.checks.filter((c) => c.passed === false)
  return {
    chip: failed.length ? ATTENTION('Needs a person') : GOOD('Completed'),
    headline: failed.length ? `${failed.length} of ${path.checks.length} lines of the path failed` : `${path.summary.passed} lines of the path passed`,
    cards: failed.slice(0, 3).map((c) => ({ key: c.id, chip: ATTENTION('Failed'), title: c.label, text: c.detail })),
    notes: pathNote(run),
  }
}

/** After Run the judge: how many drafts the AI grader passed on every question. It only advises. */
export function judgeResult(run: RunState | null): Happened {
  const judge = run?.judge
  if (!judge) return { todo: 'Press Run the judge first. It grades each draft, so the drafts must exist.' }
  const graded = judge.drafts.filter((d) => d.status === 'graded' && d.results.length)
  const clean = graded.filter((d) => d.passed_all).length
  return {
    chip: graded.length && clean === graded.length ? GOOD('Completed') : QUIET('Waiting for you'),
    headline: graded.length ? `${clean} of ${graded.length} graded drafts passed every question` : 'No draft could be graded',
    cards: [],
    notes: [{ label: 'NOTE', text: 'The grader only advises. A person decides.' }],
  }
}
