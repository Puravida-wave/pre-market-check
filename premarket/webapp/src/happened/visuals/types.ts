import type { Chip, Cite } from '../types'

// One evidence picture for each chapter, as data. Each is built from the facts the screen holds and drawn by features/chapter/visuals.
// Every picture carries `summary`, the sentence a screen reader hears instead of the drawing.

/** A box of a count strip: a number and what it counts. */
interface CountStep {
  value: string
  label: string
  tone: 'plain' | 'good' | 'attention'
}

export interface CountStrip {
  title: string
  steps: CountStep[]
  verdict: { label: string; ready: boolean }
}

interface AlertRow {
  line: number
  category: string
  level: string
  acknowledged: boolean
  name: string
  at: string
  /** A red alert nobody acknowledged: the one that blocks. */
  blocks: boolean
}

export interface AlertsVisual {
  kind: 'alerts'
  file: string
  rows: AlertRow[]
  simple: CountStrip
  system: CountStrip
  summary: string
}

/** A bar or a mark on the 24 hour line. Times are minutes after midnight UTC. */
interface DaySegment {
  from: number
  to: number
  tone: 'open' | 'quiet'
  text: string
}

export interface DayMark {
  at: number
  text: string
  /** An open, the time a result must be ready by, or a run. */
  tone: 'open' | 'ready' | 'run'
}

export interface DayRow {
  key: string
  label: string
  /** Where the market is in its day, or what the row is. */
  chip: Chip | null
  detail: string
  segments: DaySegment[]
  marks: DayMark[]
  /** A holiday the day before: shown at the left edge of the line. */
  holiday: string | null
}

export interface DayLineData {
  rows: DayRow[]
  now: { at: number; label: string } | null
}

export interface BorrowRow {
  bank: string
  line: number
  asked: string
  /** The approved cell as it arrived. Null when it is empty. */
  approved: string | null
}

export interface DayVisual {
  kind: 'day'
  line: DayLineData
  borrow: BorrowRow[]
  summary: string
}

export interface RatioRow {
  bank: string
  line: number
  /** Approved divided by requested. Null when a cell is empty: a blank is never divided. */
  ratio: number | null
  chip: Chip
  tone: Chip['tone']
}

export interface RatioVisual {
  kind: 'ratio'
  rows: RatioRow[]
  limit: { value: number; setBy: string } | null
  /** The borrow check carries the limit in its own words. */
  applied: boolean
  /** "ratio = approved / requested = 61200000 / 76500000 = 0.80" for J.P. Morgan. */
  sum: string | null
  limitText: string
  note: string | null
  summary: string
}

export interface InstructionCell {
  title: string
  sub: string
  /** Where the chain stops: this cell is the break point. */
  stops?: boolean
  /** The cell is a gap: nothing is there. */
  missing?: boolean
}

export interface InstructionRow {
  key: string
  instruction: InstructionCell
  change: InstructionCell
  live: InstructionCell
  outcome: InstructionCell & { chip: Chip }
}

interface JoinedLine {
  label: string
  text: string
  cite?: Cite
}

export interface JoinedCard {
  title: string
  lines: JoinedLine[]
  /** The name the pieces are about: "AAPL". */
  name: string
  /** The findings of the run that cite any of the pieces, each with every source it quoted. Empty until the run ends. */
  findings: { title: string; sources: Cite[] }[]
  /** One finding cites both the restriction and the position break: the agents joined them. */
  together: boolean
}

export interface InstructionsVisual {
  kind: 'instructions'
  rows: InstructionRow[]
  joined: JoinedCard | null
  summary: string
}

export const LAYER_IDS = ['prompt', 'rules', 'hook'] as const
export type LayerId = (typeof LAYER_IDS)[number]

export interface LayerRequest {
  key: string
  action: string
  reason: string
  /** How many times the same request was made. */
  times: number
  stoppedBy: LayerId
  at: string
}

export interface LayersVisual {
  kind: 'layers'
  requests: LayerRequest[]
  /** The log, as the hook wrote it: a block of lines for each call it shows. */
  log: string[][]
  /** The calls the guard stopped that are none of the requests: Claude's own exploring commands and anything else. */
  also: LayerRequest[]
  summary: string
}

export interface Statement {
  kind: 'Fact' | 'Guess'
  text: string
  /** The files and lines the agent quoted. A guess has none. */
  sources: Cite[]
}

export interface FlowStep {
  actor: string
  label: string
  detail: string
  chip: Chip | null
}

export interface LondonVisual {
  kind: 'london'
  title: string
  statements: Statement[]
  flow: FlowStep[]
  summary: string
}

export interface ScoreLine {
  label: string
  found: boolean
  /** `outOfDate`: the scorer calls it out of date, not a miss. */
  outcome: { ok: boolean; expected: string; outOfDate: boolean }
  owner: { ok: boolean; expected: string }
}

export interface ScoreVisual {
  kind: 'score'
  lines: ScoreLine[]
  /** What the scorer wrote: how many lines were found, with the right outcome, with the right owner. */
  totals: { found: string; outcome: string; owner: string } | null
  summary: string
}

export interface ChangeVisual {
  kind: 'change'
  name: string
  before: { clock: string; label: string }
  after: { clock: string; label: string; blocking: boolean }
  owner: string
  summary: string
}

export interface RunsVisual {
  kind: 'runs'
  line: DayLineData
  card: { owner: string; deputy: string; readyBy: string }
  note: string | null
  summary: string
}

export type Visual = AlertsVisual | DayVisual | RatioVisual | InstructionsVisual | LayersVisual | LondonVisual | ScoreVisual | ChangeVisual | RunsVisual
