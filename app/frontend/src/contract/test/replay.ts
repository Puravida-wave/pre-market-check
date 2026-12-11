// What the real server answered, as the answers of the page's fake server. A read is answered with what the server answered at the moment the replay
// stands at; a change is answered with the first of the recorded changes the test named that has its method and address and was not used yet. A request
// with no recorded answer fails like a lost server and is listed as unanswered: one moment is never filled in from another.
import type { Reply, Seen } from '../../test/fakeServer'
import type { Answers } from '../../test/sent'
import { aMoment, everyRecorded, recorded } from './recorded'

/** One change the page sent: the method, the address and the body. */
export interface Sent {
  method: string
  path: string
  body: unknown
}

/** The changes among the requests a fake server saw, in order: every one that is not a read. */
export const changesSeen = (seen: readonly Seen[]): Sent[] => (
  seen.filter((one) => one.method !== 'GET').map(({ method, url, body }) => ({ method, path: url, body }))
)

export interface Replay {
  /** What the fake server answers, by `METHOD /address`: every endpoint anything was recorded for. */
  answers: Answers
  /** From now on a read is answered as at another moment: what the page reads after a change. */
  moveTo(moment: string): void
  /** The requests of `asked` (`GET /api/meta`, the address with its query) that no recorded answer was found for. A test should find this list empty. */
  unanswered(asked: readonly string[]): string[]
}

/** The same address, however its query was encoded. */
const same = (asked: string, kept: string): boolean => decodeURIComponent(asked) === decodeURIComponent(kept)

export function replayOf(moment: string, changes: readonly string[] = []): Replay {
  let now = aMoment(moment)
  const waiting = changes.map(recorded)
  const served: string[] = []
  const read = (url: string) => everyRecorded().find((one) => one.moment === now && one.method === 'GET' && same(url, one.path))
  const change = (method: string, url: string) => {
    const at = waiting.findIndex((one) => one.method === method && same(url, one.path))
    return at < 0 ? undefined : waiting.splice(at, 1)[0]
  }
  const reply = (seen: Seen): Reply => {
    const found = seen.method === 'GET' ? read(seen.url) : change(seen.method, seen.url)
    if (found === undefined) throw new TypeError(`No answer was recorded for ${seen.method} ${seen.url} at ${now}.`)
    served.push(`${seen.method} ${seen.url}`)
    return { status: found.status, json: found.answer }
  }
  const endpoints = new Set(everyRecorded().map((one) => `${one.method} ${one.path.split('?')[0]}`))
  return {
    answers: Object.fromEntries([...endpoints].map((endpoint) => [endpoint, reply])),
    moveTo: (next) => {
      now = aMoment(next)
    },
    unanswered: (asked) => {
      const left = [...served]
      const missed: string[] = []
      for (const request of asked) {
        const at = left.indexOf(request)
        if (at < 0) missed.push(request)
        else left.splice(at, 1)
      }
      return missed
    },
  }
}
