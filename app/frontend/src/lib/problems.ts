import type { Schema } from '../api/types'

/** What the server says of a part of an answer it could not read: the part's key in the answer, and one plain sentence. */
export type Problem = Schema<'Problem'>

/**
 * The server says which part of an answer it could not read, and why: `{part, sentence}`. These are the sentences for one part. The page matches
 * nothing by words.
 */
export const sentencesFor = (part: string, problems: readonly Problem[]): string[] => (
  problems.filter((problem) => problem.part === part).map((problem) => problem.sentence)
)

/** Whether the server said it could not read this part. A part that is null with no problem is a part that is not there, and says so in its own words. */
export const couldNotRead = (part: string, problems: readonly Problem[]): boolean => sentencesFor(part, problems).length > 0

/** What is said where a part is null and the server gave no sentence for it: that is said too, never left blank. */
export const NO_REASON = 'This part could not be read, and the server did not say why.'

/** The sentences to say in place of a part that is null: the server's own, or that it gave none. */
export const reasonsFor = (part: string, problems: readonly Problem[]): string[] => {
  const own = sentencesFor(part, problems)
  return own.length > 0 ? own : [NO_REASON]
}

/** A part of an answer in words: the key the server keeps it under (`hold_or_trade`) is not a word a person reads. */
export const partWords = (part: string): string => part.replace(/_/g, ' ')

/** The problems that name a part the screen does not show as null: they still reach the person, at the top of the screen. */
export const unplaced = (problems: readonly Problem[], shown: readonly string[]): Problem[] => problems.filter((problem) => !shown.includes(problem.part))
