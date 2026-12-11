// A recorded request, read: what was sent and what was asked in its address, and the type of the call that asks it again through the App's client.
import type { Recorded } from './recorded'
import { isRecord, type Api } from './theirs'

/** The call a screen makes for one recorded request: with the App's client, the address, the day, the file or the body of the request as it was recorded. */
export type Ask = (api: Api, one: Recorded) => Promise<unknown>

const missing = (one: Recorded, what: string): Error => new Error(`${one.name} was recorded without ${what}, so the client cannot be asked the same.`)

/** What was sent, as an object: nothing for a request that sent nothing. */
export const sentObject = (one: Recorded): Record<string, unknown> => (isRecord(one.sent) ? one.sent : {})

/**
 * A text of what was sent: `by` of the body, or `id` of its `about`. A request that was refused for leaving a text out (a decision with no digest)
 * cannot be made by the client, whose calls require it: the client then sends an empty one, and the refusal is read as it was recorded.
 */
export function said(one: Recorded, key: string, from: unknown = one.sent): string {
  const found = isRecord(from) ? from[key] : undefined
  if (typeof found === 'string') return found
  if (one.status >= 400) return ''
  throw missing(one, `\`${key}\` in what was sent`)
}

/** A word of what was sent that must be one of a few: `hold` or `trade`. */
export function word<T extends string>(one: Recorded, key: string, allowed: readonly T[], from: unknown = one.sent): T {
  const found = allowed.find((known) => known === said(one, key, from))
  if (found === undefined) throw missing(one, `one of ${allowed.join(', ')} as \`${key}\``)
  return found
}

/** A value of the address's query: the day, the path of a file, a page. */
export function inAddress(one: Recorded, key: string): string {
  const found = new URLSearchParams(one.path.split('?')[1]).get(key)
  if (found === null) throw missing(one, `\`${key}\` in its address`)
  return found
}

/** The day a file's address names: `practice` in `/api/days/practice/file?path=x`. */
export function dayInAddress(one: Recorded): string {
  const found = /^\/api\/days\/([^/]+)\/file/.exec(one.path)?.[1]
  if (found === undefined) throw missing(one, 'a day in its address')
  return found
}

/** The id of a process the address names: `p1` in `/api/processes/p1`. */
export function processInAddress(one: Recorded): string {
  const found = /^\/api\/processes\/([^/?]+)/.exec(one.path)?.[1]
  if (found === undefined) throw missing(one, 'a process in its address')
  return found
}

/** A text the body may leave out (a note, a reason, a time of day, the day): undefined when it did not send one. A form leaves the key out then. */
export const maybe = (one: Recorded, key: string): string | undefined => (typeof sentObject(one)[key] === 'string' ? said(one, key) : undefined)

/** A yes or no the body may leave out: undefined when it did not send one. */
export const maybeFlag = (one: Recorded, key: string): boolean | undefined => (
  typeof sentObject(one)[key] === 'boolean' ? sentObject(one)[key] === true : undefined
)
