import { plural } from '@shared/lib/format'
import type { Feedback, Learning } from './types'

/**
 * One kind of record, counted as the rows of the server's list, or said to be unread when the server could not read it. A list that could not be read
 * is never counted as 0.
 */
const kind = (list: readonly unknown[] | null, one: string, what: string): string => (list === null ? `${what} not read` : plural(list.length, one))

/**
 * The sentence the screen starts with: how many records of each kind are on file for the day, counted as rows of the server's lists, and which kinds
 * could not be read.
 */
export function decisionsSentence(feedback: Feedback): string {
  const drafts = kind(feedback.drafts, 'decision', 'decisions')
  const explanations = kind(feedback.explanations, 'confirmation', 'confirmations')
  const holds = kind(feedback.hold_or_trade, 'hold or trade', 'holds and trades')
  const notes = kind(feedback.notes, 'note', 'notes')
  return `On file for this day: ${drafts}${feedback.drafts === null ? '' : ' on drafts'}, ${explanations}, ${holds} and ${notes}.`
}

/** What the decisions became, as the server counts them: the labelled cases, and the changes to a skill that wait for a named person. */
export function learningWords(learning: Learning): string {
  const proposals = learning.proposals.length
  const waiting = `${plural(proposals, 'change')} to a skill ${proposals === 1 ? 'waits' : 'wait'} for a person`
  return `What the decisions became: ${plural(learning.cases, 'labelled case')}, and ${waiting}. Nothing here changes the model.`
}

/** Is nothing at all on file for the day: each of the four lists was read and holds no row. A list that could not be read is never counted as empty. */
export const isEmptyRecord = (feedback: Feedback): boolean => (
  [feedback.drafts, feedback.explanations, feedback.hold_or_trade, feedback.notes].every((list) => list !== null && list.length === 0)
)
