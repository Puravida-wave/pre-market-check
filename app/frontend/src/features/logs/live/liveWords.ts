import { plural } from '@shared/lib/format'
import type { Entry, LiveLine, Running } from '../../../api/live'

/** The step a process is at, in words, as the server numbered and named it: "step 3 of 6: Check the clocks". */
export const stepWords = (step: NonNullable<Running['step']>): string => `step ${step.number} of ${step.of}: ${step.name}`

/** The one line that says how many lines the server let go before the lines under it: it gives the figure, the page only says it. */
export const letGoWords = (count: number): string => `${plural(count, 'line')} ${count === 1 ? 'was' : 'were'} let go.`

/** The words of the button that goes back to the newest line, with how many lines came while the person read further up, when some did. */
export const jumpWords = (fresh: number): string => (fresh === 0 ? 'Jump to the latest' : `Jump to the latest (${fresh} new)`)

/** What the guard did with a call, in a word: it blocked it, or it allowed it. The server's tone says which. */
export const guardWords = (tone: LiveLine['tone']): string => (tone === 'blocked' ? 'Guard blocked' : 'Guard allowed')

/** What an entry says: the server's words for a line, and the page's for the note of the lines let go. */
export const entryWords = (entry: Entry): string => (entry.kind === 'line' ? entry.line.text : letGoWords(entry.count))
