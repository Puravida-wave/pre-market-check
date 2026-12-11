import type { Schema } from '../../api/types'

// The answer of GET /history by the names of the server's document. A part of an answer is named from the answer it is in.

/** The record kept for good: whether it is intact, its tables, and its newest rows a page at a time. */
export type History = Schema<'KeptHistory'>
export type HistoryTable = NonNullable<History['tables']>[number]
export type HistoryRow = NonNullable<History['latest']>[number]
