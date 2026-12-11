import type { Schema } from '../../api/types'

// The answer of GET /feedback by the names of the server's document. A part of it is named from the answer it is in.

export type Feedback = Schema<'Feedback'>
export type FeedbackDraft = NonNullable<Feedback['drafts']>[number]
export type FeedbackExplanation = NonNullable<Feedback['explanations']>[number]
export type FeedbackHold = NonNullable<Feedback['hold_or_trade']>[number]
export type FeedbackNote = NonNullable<Feedback['notes']>[number]
export type Memory = NonNullable<Feedback['memory']>
export type MemoryIssue = Memory['issues'][number]
export type Learning = Feedback['learning']
