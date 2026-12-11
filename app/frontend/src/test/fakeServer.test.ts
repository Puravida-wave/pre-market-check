import { afterEach, describe, expect, it, vi } from 'vitest'
import { fakeServer } from './fakeServer'
import { held } from './held'
import { LATE_MS, tick } from './time'

describe('the fake server holds an answer back only on the fake clock', () => {
  afterEach(() => vi.useRealTimers())

  it('fails, naming the request, when an answer is held back on the real clock: how late it comes would depend on the machine', async () => {
    const server = fakeServer({ 'GET /api/slow': { json: {}, delayMs: 5 } })
    await expect(server.fetch('/api/slow')).rejects.toThrow('GET /api/slow is held back 5 ms on the real clock.')
  })

  it('answers a held request when the fake clock has moved that far, and not before', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const server = fakeServer({ 'GET /api/slow': { json: { ok: true }, delayMs: LATE_MS } })
    let answered = false
    const asking = server.fetch('/api/slow').then((response) => {
      answered = true
      return response
    })
    await tick(LATE_MS - 1000)
    expect(answered).toBe(false)
    await tick(1000)
    expect(answered).toBe(true)
    expect(await (await asking).json()).toEqual({ ok: true })
  })

  it('answers at once, and records the request, when no delay is asked', async () => {
    const server = fakeServer({ 'POST /api/now': { json: { ok: true } } })
    const response = await server.fetch('/api/now?day=practice', { method: 'POST', body: JSON.stringify({ by: 'Ana Ruiz' }) })
    expect(response.status).toBe(200)
    expect(server.sent('POST /api/now')).toEqual([{ by: 'Ana Ruiz' }])
    expect(server.asked()).toEqual(['POST /api/now?day=practice'])
  })
})

describe('the fake server holds an answer until a test lets it go', () => {
  it('holds the answer on the real clock, with no timer, until the promise settles, and then answers what was asked', async () => {
    const gate = held()
    const server = fakeServer({ 'GET /api/waiting': { json: { ok: true }, held: gate.until } })
    let answered = false
    const asking = server.fetch('/api/waiting').then((response) => {
      answered = true
      return response
    })
    await Promise.resolve()
    expect(answered).toBe(false)
    gate.release()
    expect(await (await asking).json()).toEqual({ ok: true })
    expect(server.asked()).toEqual(['GET /api/waiting'])
  })
})

