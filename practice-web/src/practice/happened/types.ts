import type { ActivityEvent, AgentStatus, AnswerKey, HandoverResult, Ready, RunState, Schedule, Setting } from '../../shared/api/types'
import type { Entry } from '../../shared/lib/glossary'
import type { DeskFacts } from './chapter0'
import type { HelperFile } from './chapter4'

/** Everything What happened reads. Nothing in a result is written by hand: each line comes from one of these. */
export interface Facts {
  day: string
  run: RunState | null
  /** The clock the practice day is judged at, "07:45". */
  clock: string | null
  /** The clock of the task on screen, "14:15". */
  taskClock: string
  settings: Setting[] | null
  /** Who this person is, and the roles of the desk. */
  desk: DeskFacts | null
  /** What the check of this machine said last, or null when it has not been asked. */
  ready: Ready | null
  /** The four helpers' files, as the server gave them. Null until they have been read. */
  helpers: HelperFile[] | null
  activity: ActivityEvent[]
  agent: AgentStatus | null
  card: Record<string, unknown>
  handover: HandoverResult | null
  /** The answer key a person wrote, or null when there is none. */
  answerKey: AnswerKey | null
  schedule: Schedule | null
}

/** The dot of a chip: jade for what is fine, ochre for what needs a person, grey for what is quiet. */
export type Tone = 'good' | 'attention' | 'quiet'

export interface Chip {
  label: string
  tone: Tone
}

/** Where a line of a card comes from. A file and a line opens in Files. Anything else is a plain tag. */
export interface Cite {
  text: string
  open?: { file: string; line: number }
}

export interface ItemCard {
  key: string
  chip: Chip
  title: string
  text: string
  /** A card that lists things, such as the agent's facts, shows them one to a line. */
  lines?: string[]
  cite?: Cite
  /** The classifier's rule that gave the item its state, shown on hover beside the chip. */
  trace?: Entry
  /** Where to go from this card: a link in words. */
  link?: { text: string; href: string }
}

type NoteLabel = 'WHY' | 'TRY' | 'ALSO' | 'NOTE' | 'PATH' | 'ROUTED' | 'JOINED'

export interface Note {
  label: NoteLabel
  text: string
}

export interface Result {
  chip: Chip
  headline: string
  detail?: string
  cards: ItemCard[]
  notes: Note[]
  /** "Now in place: ..." */
  inPlace?: string
}

/** What to show: a result, or one plain sentence on what to do first when the data is not there yet. */
export type Happened = Result | { todo: string }

export const isTodo = (h: Happened): h is { todo: string } => 'todo' in h

/** Every line of words a result shows, one after the other: for finding the words of the glossary in what a person reads. */
export const textOf = (h: Happened): string[] => (isTodo(h) ? [h.todo] : [h.chip.label, h.headline, h.detail ?? '', ...h.cards.flatMap((c) => [c.chip.label, c.title, c.text, ...(c.lines ?? [])]), ...h.notes.map((n) => n.text), h.inPlace ?? ''])
