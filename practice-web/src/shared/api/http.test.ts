import { describe, expect, it, vi } from 'vitest'
import { ApiError, plainMessage } from './errors'
import { createHttp, readMetaToken } from './http'

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('readMetaToken', () => {
  it('reads the token the server filled in, and is empty in development', () => {
    document.head.innerHTML = '<meta name="app-token" content="abc123">'
    expect(readMetaToken()).toBe('abc123')
    document.head.innerHTML = '<meta name="app-token" content="">'
    expect(readMetaToken()).toBe('')
    document.head.innerHTML = ''
    expect(readMetaToken()).toBe('')
  })
})

describe('the http client', () => {
  it('sends the token and the json header on a change, and neither on a read', async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, { ok: true }))
    const http = createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'tok' })
    await http.request('GET', '/api/meta')
    await http.request('POST', '/api/runs/practice/cite')
    const [, getInit] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    const [, postInit] = fetchMock.mock.calls[1] as unknown as [string, RequestInit]
    expect((getInit.headers as Record<string, string>)['X-App-Token']).toBeUndefined()
    expect((postInit.headers as Record<string, string>)['X-App-Token']).toBe('tok')
    expect((postInit.headers as Record<string, string>)['Content-Type']).toBe('application/json')
    expect(postInit.body).toBe('{}')
  })

  it('asks /api/session for a token when the page has none', async () => {
    const fetchMock = vi.fn(async (url: string) => (url === '/api/session' ? jsonResponse(200, { token: 'dev-token' }) : jsonResponse(200, { ok: true })))
    const http = createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => '' })
    await http.request('PUT', '/api/card', { body: { owner: 'Ana' } })
    await http.request('PUT', '/api/card', { body: { owner: 'Ana' } })
    const calls = fetchMock.mock.calls as unknown as [string, RequestInit][]
    expect(calls.filter(([url]) => url === '/api/session')).toHaveLength(1)
    expect((calls[1]![1].headers as Record<string, string>)['X-App-Token']).toBe('dev-token')
    expect(calls[1]![1].body).toBe('{"owner":"Ana"}')
  })

  it('turns the server’s error body into an ApiError with its plain sentence', async () => {
    const http = createHttp({
      fetch: (async () => jsonResponse(403, { error: { code: 'read_only', message: 'This day is read-only. Make a test copy first.' } })) as unknown as typeof fetch,
      metaToken: () => 'tok',
    })
    const error = await http.request('PUT', '/api/scenarios/practice/cell', { body: {} }).catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 403, code: 'read_only', message: 'This day is read-only. Make a test copy first.' })
  })

  it('says something plain when the answer is not json at all', async () => {
    const http = createHttp({ fetch: (async () => new Response('<html>Bad gateway</html>', { status: 502 })) as unknown as typeof fetch, metaToken: () => 'tok' })
    const error = (await http.request('GET', '/api/meta').catch((e) => e)) as ApiError
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(502)
    expect(error.message).toBe('The server hit a problem. Try again in a moment.')
    expect(error.message).not.toContain('html')
  })

  it('reports a server that cannot be reached', async () => {
    const http = createHttp({ fetch: (async () => { throw new TypeError('Failed to fetch') }) as unknown as typeof fetch, metaToken: () => 'tok' })
    const error = (await http.request('GET', '/api/meta').catch((e) => e)) as ApiError
    expect(error).toMatchObject({ status: 0, code: 'network' })
    expect(error.message).toBe('The app could not reach the server. Check that it is still running.')
  })

  it('refreshes the token once after a 403 and tries again', async () => {
    let session = 0
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url === '/api/session') return jsonResponse(200, { token: ++session === 1 ? 'new-token' : 'newer' })
      const token = (init?.headers as Record<string, string>)['X-App-Token']
      return token === 'new-token' ? jsonResponse(200, { ok: true }) : jsonResponse(403, { error: { code: 'bad_token', message: 'This page is out of date. Reload it.' } })
    })
    const http = createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'stale-token' })
    await expect(http.request('POST', '/api/runs/practice/cite')).resolves.toEqual({ ok: true })
    const urls = (fetchMock.mock.calls as unknown as [string][]).map(([u]) => u)
    expect(urls.filter((u) => u === '/api/runs/practice/cite')).toHaveLength(2)
  })

  it('does not retry a 403 that is not about the token', async () => {
    const fetchMock = vi.fn(async (url: string) =>
      url === '/api/session' ? jsonResponse(200, { token: 'tok' }) : jsonResponse(403, { error: { code: 'read_only', message: 'This day is read-only. Make a test copy first.' } }),
    )
    const http = createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'tok' })
    await expect(http.request('PUT', '/api/scenarios/practice/cell', { body: {} })).rejects.toMatchObject({ status: 403 })
    const urls = (fetchMock.mock.calls as unknown as [string][]).map(([u]) => u)
    expect(urls.filter((u) => u === '/api/scenarios/practice/cell')).toHaveLength(1)
  })

  it('sends a delete with the token and no body', async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, { ok: true }))
    const http = createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'tok' })
    await http.request('DELETE', '/api/runs/practice')
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(init.method).toBe('DELETE')
    expect(init.body).toBeUndefined()
    expect((init.headers as Record<string, string>)['X-App-Token']).toBe('tok')
  })

  it('gives a request the page\'s own time limit by default, and none at all when the caller says the server ends the call itself', async () => {
    vi.useFakeTimers()
    try {
      const signals: (AbortSignal | null | undefined)[] = []
      const slow = (async (_url: string, init?: RequestInit) => {
        signals.push(init?.signal)
        await new Promise((resolve) => setTimeout(resolve, 3_600_000))
        return jsonResponse(200, { ok: true })
      }) as unknown as typeof fetch
      const http = createHttp({ fetch: slow, metaToken: () => 'tok' })
      const limited = http.request('GET', '/api/version')
      const unlimited = http.request('POST', '/api/terminal', { timeoutMs: null })
      await vi.advanceTimersByTimeAsync(3_600_000)
      await expect(unlimited).resolves.toEqual({ ok: true })
      await limited
      expect(signals.map((signal) => signal?.aborted)).toEqual([true, false])
    } finally {
      vi.useRealTimers()
    }
  })

  it('leaves no listener on the caller\'s signal after a request is over, however many are made on it', async () => {
    const signal = new AbortController().signal
    const added = vi.spyOn(signal, 'addEventListener')
    const removed = vi.spyOn(signal, 'removeEventListener')
    const http = createHttp({ fetch: vi.fn(async () => jsonResponse(200, { ok: true })) as unknown as typeof fetch, metaToken: () => 'tok' })
    for (let i = 0; i < 25; i += 1) await http.request('GET', '/api/version', { signal })
    expect(added).toHaveBeenCalledTimes(25)
    expect(removed).toHaveBeenCalledTimes(25)
  })
})

describe('plainMessage', () => {
  it('never shows a stack trace or an absolute path', () => {
    const trace = new ApiError(500, 'oops', 'Traceback (most recent call last):\n  File "/Users/ana/premarket-agent/premarket/practice/app.py", line 4')
    expect(plainMessage(trace)).toBe('The server hit a problem. Try again in a moment.')
    const path = new ApiError(404, 'not_found', 'No file at /Users/ana/Downloads/premarket-agent/runs/practice/evidence.json')
    expect(plainMessage(path)).toBe('No file at runs/practice/evidence.json')
  })

  it('says plainly that the guard does not work when the agent will not start for that, whatever the server wrote', () => {
    const guard = new ApiError(503, 'guard_not_working', 'The guard hook did not answer: ./pm ready says why.')
    expect(plainMessage(guard)).toBe("The guard isn't working on this machine, so the agent won't start. Ask the facilitator.")
    expect(plainMessage(new ApiError(503, 'other', 'Something else.'))).toBe('Something else.')
  })

  it('has a sentence for anything that is not an ApiError', () => {
    expect(plainMessage(new Error('boom'))).toBe('Something went wrong in the app. Reload the page and try again.')
    expect(plainMessage(undefined)).toBe('Something went wrong in the app. Reload the page and try again.')
  })
})
