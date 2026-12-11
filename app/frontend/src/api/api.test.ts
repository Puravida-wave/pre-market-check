import { createHttp } from '@shared/api/http'
import { ApiError } from '@shared/api/errors'
import { describe, expect, expectTypeOf, it } from 'vitest'
import { fakeServer } from '../test/fakeServer'
import { createApi } from './api'

/** What the generator writes for an operation that takes no parameter. */
interface NoParameters {
  query?: never
  header?: never
  path?: never
  cookie?: never
}

/** The paths of a made-up document: the generated one has no change in it yet, and what is held here is how a path becomes a request. */
interface Paths {
  '/api/version': {
    get: { parameters: { query?: { day?: string }; path?: never }; responses: { 200: { content: { 'application/json': { version: string } } } } }
  }
  '/api/days/{day}/file': {
    get: {
      parameters: { query: { path: string }; path: { day: string } }
      responses: { 200: { content: { 'application/json': { rows: number } } } }
    }
  }
  '/api/notes': {
    post: {
      parameters: NoParameters
      requestBody: { content: { 'application/json': { text: string } } }
      responses: { 200: { content: { 'application/json': { ok: boolean } } } }
    }
  }
  '/api/settings': {
    put: {
      parameters: NoParameters
      requestBody: { content: { 'application/json': { key: string; value: string } } }
      responses: { 200: { content: { 'application/json': { ok: boolean } } } }
    }
  }
}

function apiOver(answers: Parameters<typeof fakeServer>[0], metaToken = 'token-1') {
  const server = fakeServer(answers)
  return { api: createApi<Paths>(createHttp({ fetch: server.fetch, metaToken: () => metaToken })), server }
}

describe('a read', () => {
  it('asks for the address with its query, and hands back the answer as the server gave it', async () => {
    const { api, server } = apiOver({ 'GET /api/version': { json: { version: 'v7' } } })
    expect(await api.get('/api/version', { query: { day: 'practice' } })).toEqual({ version: 'v7' })
    expect(server.asked()).toEqual(['GET /api/version?day=practice'])
  })

  it('sends no token and no body with a read', async () => {
    const { api, server } = apiOver({ 'GET /api/version': { json: { version: 'v7' } } })
    await api.get('/api/version')
    expect(server.seen[0]?.headers.get('X-App-Token')).toBeNull()
    expect(server.seen[0]?.headers.get('Content-Type')).toBeNull()
    expect(server.seen[0]?.body).toBeUndefined()
  })

  it('writes the query the way the contract reads it: encoded, and with no key that has no value', async () => {
    const { api, server } = apiOver({ 'GET /api/version': { json: { version: 'v7' } } })
    await api.get('/api/version', { query: { day: 'best case/1' } })
    await api.get('/api/version', { query: { day: undefined } })
    expect(server.asked()).toEqual(['GET /api/version?day=best%20case%2F1', 'GET /api/version'])
  })

  it('puts the parts of the path in their places, each encoded', async () => {
    const { api, server } = apiOver({ 'GET /api/days/best%20case/file': { json: { rows: 3 } } })
    await api.get('/api/days/{day}/file', { params: { day: 'best case' }, query: { path: 'a/b.csv' } })
    expect(server.asked()).toEqual(['GET /api/days/best%20case/file?path=a%2Fb.csv'])
  })

  it('passes the caller its way to stop a read and the time it may take', async () => {
    const { api, server } = apiOver({ 'GET /api/version': { json: { version: 'v7' } } })
    const stop = new AbortController()
    await api.get('/api/version', { signal: stop.signal, timeoutMs: 2500 })
    expect(server.seen[0]?.signal).toBeDefined()
  })
})

describe('a change', () => {
  it('carries the token of the page, the JSON content type and the body', async () => {
    const { api, server } = apiOver({ 'POST /api/notes': { json: { ok: true } } }, 'from-the-page')
    expect(await api.post('/api/notes', { body: { text: 'hello' } })).toEqual({ ok: true })
    const sent = server.seen[0]
    expect(sent?.headers.get('X-App-Token')).toBe('from-the-page')
    expect(sent?.headers.get('Content-Type')).toBe('application/json')
    expect(sent?.body).toEqual({ text: 'hello' })
  })

  it('does the same for a PUT', async () => {
    const { api, server } = apiOver({ 'PUT /api/settings': { json: { ok: true } } })
    await api.put('/api/settings', { body: { key: 'limit', value: '0.8' } })
    expect(server.seen[0]?.method).toBe('PUT')
    expect(server.seen[0]?.body).toEqual({ key: 'limit', value: '0.8' })
  })
})

describe('the token of a development server', () => {
  it('is asked of GET /api/session when the page has none, once, and kept for every change after it', async () => {
    const { api, server } = apiOver(
      { 'GET /api/session': { json: { token: 'from-the-session' } }, 'POST /api/notes': { json: { ok: true } } },
      '',
    )
    await api.post('/api/notes', { body: { text: 'one' } })
    await api.post('/api/notes', { body: { text: 'two' } })
    expect(server.asked()).toEqual(['GET /api/session', 'POST /api/notes', 'POST /api/notes'])
    expect(server.seen.slice(1).map((one) => one.headers.get('X-App-Token'))).toEqual(['from-the-session', 'from-the-session'])
  })

  it('is not asked of the server for a read', async () => {
    const { api, server } = apiOver({ 'GET /api/version': { json: { version: 'v1' } } }, '')
    await api.get('/api/version')
    expect(server.asked()).toEqual(['GET /api/version'])
  })
})

describe('a refusal', () => {
  it('is an ApiError with the status, the code and the server\'s own sentence, word for word', async () => {
    const message = 'That market is closed. Nothing can be decided for it.'
    const { api } = apiOver({ 'POST /api/notes': { status: 409, json: { error: { code: 'nothing_to_decide', message } } } })
    const refusal = await api.post('/api/notes', { body: { text: 'x' } }).catch((error: unknown) => error)
    expect(refusal).toBeInstanceOf(ApiError)
    expect(refusal).toMatchObject({ status: 409, code: 'nothing_to_decide', message })
  })

  it('is told apart from a lost server, which has no status', async () => {
    const { api } = apiOver({ 'GET /api/version': 'unreachable' })
    const lost = await api.get('/api/version').catch((error: unknown) => error)
    expect(lost).toBeInstanceOf(ApiError)
    expect(lost).toMatchObject({ status: 0, code: 'network' })
  })
})

/** A document that disagrees with its own address: the path has a part and the operation takes none, so a call can leave it out. */
interface LoosePaths {
  '/api/days/{day}/file': {
    get: { parameters: NoParameters; responses: { 200: { content: { 'application/json': { rows: number } } } } }
  }
}

describe('a call that does not name a part of its path', () => {
  it('is a mistake of the page\'s own: it is said so and nothing is sent, never a blank in the address', () => {
    const server = fakeServer({})
    const api = createApi<LoosePaths>(createHttp({ fetch: server.fetch, metaToken: () => 'a-token-for-the-tests' }))
    expect(() => api.get('/api/days/{day}/file')).toThrow('The call to /api/days/{day}/file did not name day.')
    expect(server.seen).toEqual([])
  })
})

describe('the types', () => {
  it('give each path its answer, and offer only the paths that have the method', () => {
    const { api } = apiOver({})
    expectTypeOf(api.get<'/api/version'>).returns.resolves.toEqualTypeOf<{ version: string }>()
    expectTypeOf(api.post<'/api/notes'>).returns.resolves.toEqualTypeOf<{ ok: boolean }>()
    expectTypeOf<Parameters<typeof api.get>[0]>().toEqualTypeOf<'/api/version' | '/api/days/{day}/file'>()
    expectTypeOf<Parameters<typeof api.post>[0]>().toEqualTypeOf<'/api/notes'>()
    expectTypeOf<Parameters<typeof api.put>[0]>().toEqualTypeOf<'/api/settings'>()
  })
})
