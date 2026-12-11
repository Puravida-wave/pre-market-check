import type { TeamAgent } from '../api/agents'

/** What a list of the server's names reads like in a cell: the names in its order, or `none` for a list it gave empty (the judge reads no skill). */
export const listedWords = (items: readonly string[]): string => (items.length === 0 ? 'none' : items.join(', '))

/** A count as the server gave it, 0 too; a count that is null stays null, so that the page says it is not recorded and never prints 0. */
export const countWords = (count: number | null): string | null => (count === null ? null : String(count))

/** What a blank hand-over is for the lead and the judge, whom nobody hands work (the contract's own word). */
export const DOES_NOT_APPLY = 'does not apply'

/** What an agent that made no call in the run has for its last call. */
export const NO_CALL = 'no call'

/**
 * How many times the lead handed the agent work. The lead and the judge are handed none, so the server leaves it blank and the table says it does not
 * apply; a helper's count is a number, 0 included, and a helper with none given is null: the table says it is not recorded.
 */
export const handedWords = (agent: TeamAgent): string | null => (agent.handed === null && agent.role !== 'helper' ? DOES_NOT_APPLY : countWords(agent.handed))

/**
 * What an agent has for its last call when the server gave none: "no call" when the guard's log was read and the agent made none, and nothing when
 * the log could not be read (its counts are null too): the table says that is not recorded. The page never says an agent made no call when it cannot
 * tell.
 */
export const noCallWords = (agent: TeamAgent): string | null => (agent.calls === null ? null : NO_CALL)
