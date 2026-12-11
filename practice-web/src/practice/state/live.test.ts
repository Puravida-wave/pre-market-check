import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../shared/api'
import type { RunState } from '../../shared/api/types'
import { makeRun } from '../test/runState'
import { listenReset, liveStore, loadRun, pickRun, reloadRun, runKey, startLive, stopLive, watchRun, type RunSlot } from './live'

vi.mock('../../shared/api', () => ({ api: { getRun: vi.fn(), activity: vi.fn(), agent: vi.fn() } }))

const withVersion = (version: string): RunState => ({ ...makeRun(), version })
const deferred = <T,>() => {
  let resolve: (v: T) => void = () => undefined
  let reject: (e: unknown) => void = () => undefined
  const promise = new Promise<T>((ok, no) => { resolve = ok; reject = no })
  return { promise, resolve, reject }
}
const version = () => liveStore.get().runs['practice']?.data?.version

beforeEach(() => {
  liveStore.set({ connection: 'connecting', runs: {}, agent: null })
})
afterEach(() => vi.clearAllMocks())

describe('asking for a run while a load of it is going', () => {
  it('does not start a second load: it folds into the one going, which goes round once more', async () => {
    const first = deferred<RunState>()
    const second = deferred<RunState>()
    vi.mocked(api.getRun).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const a = loadRun('practice')
    const b = loadRun('practice')
    expect(api.getRun).toHaveBeenCalledTimes(1)
    first.resolve(withVersion('v1'))
    await vi.waitFor(() => expect(api.getRun).toHaveBeenCalledTimes(2))
    second.resolve(withVersion('v2'))
    await Promise.all([a, b])
    expect(version()).toBe('v2')
  })

  it('keeps a forced ask: the round it adds asks for the whole run, not "has it changed since v1"', async () => {
    const first = deferred<RunState>()
    vi.mocked(api.getRun).mockReturnValueOnce(first.promise).mockResolvedValueOnce(withVersion('v2'))
    const plain = loadRun('practice')
    const forced = reloadRun('practice')
    first.resolve(withVersion('v1'))
    await Promise.all([plain, forced])
    expect(vi.mocked(api.getRun).mock.calls[1]).toEqual(['practice', undefined, undefined])
  })

  it('does not force the round when nobody asked for the whole run: it sends the version it holds', async () => {
    const first = deferred<RunState>()
    vi.mocked(api.getRun).mockReturnValueOnce(first.promise).mockResolvedValueOnce({ unchanged: true })
    const a = loadRun('practice')
    const b = loadRun('practice')
    first.resolve(withVersion('v1'))
    await Promise.all([a, b])
    expect(vi.mocked(api.getRun).mock.calls[1]).toEqual(['practice', 'v1', undefined])
    expect(version()).toBe('v1')
  })

  it('makes the reload after a run wait until the screens hold the new run, not only until the old load ends', async () => {
    const old = deferred<RunState>()
    const fresh = deferred<RunState>()
    vi.mocked(api.getRun).mockReturnValueOnce(old.promise).mockReturnValueOnce(fresh.promise)
    void loadRun('practice')
    let done = false
    const reloaded = reloadRun('practice').then(() => { done = true })
    old.resolve(withVersion('before the run'))
    await vi.waitFor(() => expect(api.getRun).toHaveBeenCalledTimes(2))
    await Promise.resolve()
    expect(done).toBe(false)
    expect(version()).toBe('before the run')
    fresh.resolve(withVersion('after the run'))
    await reloaded
    expect(done).toBe(true)
    expect(version()).toBe('after the run')
  })

  it('starts a new load once the one going has ended', async () => {
    vi.mocked(api.getRun).mockResolvedValueOnce(withVersion('v1')).mockResolvedValueOnce(withVersion('v2'))
    await loadRun('practice')
    await loadRun('practice', true)
    expect(api.getRun).toHaveBeenCalledTimes(2)
    expect(version()).toBe('v2')
  })

  it('lets reloadRun swallow a failed load, and keeps the run it held', async () => {
    vi.mocked(api.getRun).mockResolvedValueOnce(withVersion('v1')).mockRejectedValueOnce(new Error('down'))
    await loadRun('practice')
    await expect(reloadRun('practice')).resolves.toBeUndefined()
    expect(version()).toBe('v1')
    expect(liveStore.get().runs['practice']!.status).toBe('ready')
  })
})

describe('the run judged at a time of day', () => {
  const ready = (version: string, at: string): RunSlot => ({ status: 'ready', data: { ...makeRun(), version, run: { ...makeRun().run!, at } }, error: null })

  it('is held under the day and the time, apart from the latest run, and asked for with its time', async () => {
    vi.mocked(api.getRun).mockResolvedValueOnce(withVersion('latest')).mockResolvedValueOnce(withVersion('morning@07:45'))
    await loadRun('practice')
    await loadRun(runKey('practice', '07:45'))
    expect(vi.mocked(api.getRun).mock.calls).toEqual([['practice', undefined, undefined], ['practice', undefined, '07:45']])
    expect(liveStore.get().runs['practice']!.data!.version).toBe('latest')
    expect(liveStore.get().runs['practice@07:45']!.data!.version).toBe('morning@07:45')
  })

  it('sends the version of that run when it asks again, and the whole run when it is told to', async () => {
    vi.mocked(api.getRun).mockResolvedValueOnce(withVersion('v1@07:45')).mockResolvedValueOnce({ unchanged: true }).mockResolvedValueOnce(withVersion('v2@07:45'))
    await loadRun('practice@07:45')
    await loadRun('practice@07:45')
    expect(vi.mocked(api.getRun).mock.calls[1]).toEqual(['practice', 'v1@07:45', '07:45'])
    await loadRun('practice@07:45', true)
    expect(vi.mocked(api.getRun).mock.calls[2]).toEqual(['practice', undefined, '07:45'])
  })

  it('reloads every run of the day that is held, after a button was pressed', async () => {
    vi.mocked(api.getRun).mockResolvedValue(withVersion('v'))
    await loadRun('practice')
    await loadRun('practice@07:45')
    vi.mocked(api.getRun).mockClear()
    await reloadRun('practice')
    expect(new Set(vi.mocked(api.getRun).mock.calls.map((c) => c[2]))).toEqual(new Set([undefined, '07:45']))
  })

  it('watches the latest run and the asked one', () => {
    vi.mocked(api.getRun).mockResolvedValue(withVersion('v'))
    watchRun('practice', '14:15')
    expect(new Set(vi.mocked(api.getRun).mock.calls.map((c) => c[2]))).toEqual(new Set([undefined, '14:15']))
    watchRun(null)
  })

  it('shows the run judged at the time when there is one, and the latest when there is none', () => {
    const latest = ready('latest', '14:15')
    const morning = ready('morning', '07:45')
    expect(pickRun(latest, morning, '07:45')).toBe(morning)
    expect(pickRun(latest, { status: 'error', data: null, error: 'There is no run judged at 07:45.' }, '07:45')).toBe(latest)
    expect(pickRun(latest, null, '07:45')).toBe(latest)
    expect(pickRun(latest, morning, null)).toBe(latest)
  })

  it('waits for the run of that time rather than show a run of another time for a moment', () => {
    const loading: RunSlot = { status: 'loading', data: null, error: null }
    expect(pickRun(ready('latest', '14:15'), loading, '07:45')).toBe(loading)
    const same = ready('latest', '07:45')
    expect(pickRun(same, loading, '07:45')).toBe(same)
  })
})


describe('a reset of the app', () => {
  type Hooks = { onReset(): void }
  const connect = (): Hooks => {
    let hooks: Hooks | null = null
    const open = vi.fn((handlers: Hooks) => { hooks = handlers; return { close: () => undefined } })
    Object.assign(api, { openEvents: open })
    vi.mocked(api.activity).mockResolvedValue({ events: [], next: 1 })
    startLive()
    expect(open).toHaveBeenCalledTimes(1)
    return hooks!
  }
  afterEach(() => stopLive())

  it('reaches everyone who listens for it when the server says so, and nobody who stopped listening', () => {
    const first = vi.fn()
    const second = vi.fn()
    const stop = listenReset(first)
    const stopSecond = listenReset(second)
    const hooks = connect()
    hooks.onReset()
    expect(first).toHaveBeenCalledTimes(1)
    expect(second).toHaveBeenCalledTimes(1)
    stop()
    hooks.onReset()
    expect(first).toHaveBeenCalledTimes(1)
    expect(second).toHaveBeenCalledTimes(2)
    stopSecond()
  })

  it('does nothing when nobody listens', () => {
    const hooks = connect()
    expect(() => hooks.onReset()).not.toThrow()
  })
})
