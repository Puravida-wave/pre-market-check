import { plural } from '@shared/lib/format'
import { useMorning, type DecideDraft, type DecideExplanation, type Morning } from './morning'

/** The rows a decision needs, split by the server's own list of what waits: what waits for a person, and what has been decided already. */
export interface DecideRows {
  waiting: { drafts: DecideDraft[]; explanations: DecideExplanation[] }
  decided: { drafts: DecideDraft[]; explanations: DecideExplanation[] }
}

type Waiting = Morning['morning']['waiting']

/** Everything that waits for a person, drafts first: the rows of the server's own two lists, as one list. The count of it is the rows, never a sum. */
const waitingNames = ({ drafts, explanations }: Waiting): string[] => [...drafts, ...explanations]

/**
 * The rows of `decide` split by the server's list of what waits. Null when `decide` could not be read: there is then no text to show, and `unread`
 * names everything that waits. A day with nothing to decide is rows that are empty, and that is not the same thing.
 */
export function decideRows({ decide, morning }: Morning): DecideRows | null {
  if (decide === null) return null
  const draftWaits = (draft: DecideDraft): boolean => morning.waiting.drafts.includes(draft.name)
  const explanationWaits = (one: DecideExplanation): boolean => morning.waiting.explanations.includes(one.item_id)
  return {
    waiting: { drafts: decide.drafts.filter(draftWaits), explanations: decide.explanations.filter(explanationWaits) },
    decided: { drafts: decide.drafts.filter((draft) => !draftWaits(draft)), explanations: decide.explanations.filter((one) => !explanationWaits(one)) },
  }
}

/**
 * What waits by the server's list, and whose text the page could not read: all of it when `decide` is null, and any name that has no row in it. The
 * page never says that nothing waits for these.
 */
export function unread({ decide, morning }: Morning): string[] {
  const { drafts, explanations } = morning.waiting
  if (decide === null) return waitingNames(morning.waiting)
  const haveDrafts = new Set(decide.drafts.map((draft) => draft.name))
  const haveExplanations = new Set(decide.explanations.map((one) => one.item_id))
  return [...drafts.filter((name) => !haveDrafts.has(name)), ...explanations.filter((name) => !haveExplanations.has(name))]
}

/** "2 drafts to decide, 1 explanation to confirm", or empty when the server's list names nothing. */
export function waitsWords({ morning }: Morning): string {
  const { drafts, explanations } = morning.waiting
  const toDecide = drafts.length > 0 ? `${plural(drafts.length, 'draft')} to decide` : ''
  const toConfirm = explanations.length > 0 ? `${plural(explanations.length, 'explanation')} to confirm` : ''
  return [toDecide, toConfirm].filter(Boolean).join(', ')
}

/** What waits for a person: the count beside the To decide tab, and the sentence that To decide starts with and Today's Needs you says. */
export interface Approvals {
  /** The rows of the server's own list of what waits, counted, or null while the morning is not read. */
  count: number | null
  sentence: string
}

/**
 * What waits for a person on the desk, from the server's own list of what waits. The tab and Today's Needs you are both made from this one function,
 * so the two never disagree. A text the page could not read is still counted, and the sentence says so: it is never counted as nothing.
 */
export function approvalsWaiting(answer: Morning | undefined): Approvals {
  if (answer === undefined) return { count: null, sentence: 'What waits for you is being read.' }
  if (!answer.morning.has_run) return { count: 0, sentence: 'Nothing waits for you: there is no run for this day.' }
  const waits = waitsWords(answer)
  const missing = unread(answer).length
  const cannotRead = missing > 0 ? `, and the text of ${plural(missing, 'item')} could not be read` : ''
  return {
    count: waitingNames(answer.morning.waiting).length,
    sentence: waits === '' ? 'Nothing waits for you.' : `Waiting for you: ${waits}${cannotRead}.`,
  }
}

/** What waits for a person on the day that is open, as the one function says it. */
export function useApprovals(): Approvals {
  return approvalsWaiting(useMorning().data)
}
