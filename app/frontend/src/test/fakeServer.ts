import { vi } from 'vitest'

/**
 * A Response whose body is read at once. A real one is read through streams, which take turns of the event loop, and a test that moves the clock by
 * hand does not wait for those: an answer would arrive one poll late.
 */
class ReadAtOnce extends Response {
  readonly #text: string

  constructor(text: string, init: ResponseInit) {
    super(text, init)
    this.#text = text
  }

  override text(): Promise<string> {
    return Promise.resolve(this.#text)
  }
}

/** One request the page sent, as the fake server saw it. */
export interface Seen {
  method: string
  /** The address with its query, as it was asked. */
  url: string
  headers: Headers
  /** The body of a change, parsed; undefined when there was none. */
  body: unknown
  signal: AbortSignal | null | undefined
}

/**
 * What the fake server answers: a body as JSON with a status, or a request that never arrives. `delayMs` holds the answer back that long on the
 * test's fake clock, and only there: on the real clock how late an answer is would depend on how busy the machine is, so the server says so and fails.
 * `held` holds the answer back until that promise settles, on any clock and with no timer: a test makes the promise, looks at the page while it waits,
 * and settles it when the page should hear.
 */
export type Reply = { status?: number; json?: unknown; text?: string; delayMs?: number; held?: Promise<unknown> } | 'unreachable'

type Answer = Reply | ((seen: Seen) => Reply)

/** Hold an answer back by `ms` of the fake clock: a test moves that clock with `tick`. */
async function late(request: string, ms: number): Promise<void> {
  if (!vi.isFakeTimers()) {
    throw new Error(`${request} is held back ${ms} ms on the real clock. Use vi.useFakeTimers({ shouldAdvanceTime: true }) and move the clock with tick().`)
  }
  await new Promise((resolve) => setTimeout(resolve, ms))
}

/**
 * A `fetch` that answers from a table of `METHOD /address` (the address without its query), and records every request. A request nobody answers for
 * is a failure that names it, so a test cannot pass on a request it did not expect.
 */
export function fakeServer(answers: Record<string, Answer>) {
  const seen: Seen[] = []
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    const record: Seen = {
      method,
      url,
      headers: new Headers(init?.headers),
      body: typeof init?.body === 'string' ? JSON.parse(init.body) : undefined,
      signal: init?.signal,
    }
    seen.push(record)
    const key = `${method} ${url.split('?')[0] ?? url}`
    const answer = answers[key]
    if (answer === undefined) throw new Error(`The fake server has no answer for ${key}.`)
    const reply = typeof answer === 'function' ? answer(record) : answer
    if (reply === 'unreachable') throw new TypeError('Failed to fetch')
    if (reply.delayMs !== undefined) await late(key, reply.delayMs)
    if (reply.held !== undefined) await reply.held
    const body = reply.text ?? JSON.stringify(reply.json ?? {})
    return new ReadAtOnce(body, { status: reply.status ?? 200, headers: { 'Content-Type': 'application/json' } })
  })
  /** The bodies sent to one address, as `METHOD /address` (the query left out), in the order they were sent. */
  const sent = (request: string): unknown[] => seen.filter((one) => `${one.method} ${one.url.split('?')[0]}` === request).map((one) => one.body)
  return { fetch, seen, sent, asked: () => seen.map((one) => `${one.method} ${one.url}`) }
}
