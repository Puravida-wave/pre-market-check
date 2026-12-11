import { renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pageOver } from '../test/page'
import { aProcess, aProcessDetail, aProcessList, aRunningProcess } from '../test/processes'
import { tick } from '../test/time'
import { PROCESS_FOLLOW_MS, PROCESS_IDLE_MS } from './polling'
import { isRunning, useProcess, useProcesses } from './processes'

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  window.history.replaceState(null, '', '/')
})
afterEach(() => vi.useRealTimers())

const asked = (page: ReturnType<typeof pageOver>, request: string) => page.server.asked().filter((one) => one === request).length

describe('the processes the App started', () => {
  it('are read every second while any of them runs, and every 10 seconds when none does', () => {
    expect([PROCESS_FOLLOW_MS, PROCESS_IDLE_MS]).toEqual([1000, 10_000])
  })

  it('asks for the processes of the day that is open, and lists them as the server did, newest first', async () => {
    window.history.replaceState(null, '', '/?day=best_case#/today')
    const list = aProcessList([aProcess({ id: 'p2' }), aProcess({ id: 'p1' })])
    const page = pageOver({ 'GET /api/processes': { json: list } })
    const { result } = renderHook(() => useProcesses(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.processes.map((one) => one.id)).toEqual(['p2', 'p1']))
    expect(page.server.asked()).toEqual(['GET /api/processes?day=best_case'])
  })

  it('reads again every second while one runs', async () => {
    const page = pageOver({ 'GET /api/processes': { json: aProcessList([aRunningProcess()]) } })
    renderHook(() => useProcesses(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, 'GET /api/processes')).toBe(1))
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page, 'GET /api/processes')).toBe(2)
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page, 'GET /api/processes')).toBe(3)
  })

  it('reads again every 10 seconds when none runs, and no sooner', async () => {
    const page = pageOver({ 'GET /api/processes': { json: aProcessList([aProcess()]) } })
    renderHook(() => useProcesses(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, 'GET /api/processes')).toBe(1))
    await tick(PROCESS_IDLE_MS - 1000)
    expect(asked(page, 'GET /api/processes')).toBe(1)
    await tick(1000)
    expect(asked(page, 'GET /api/processes')).toBe(2)
  })

  it('goes back to every second when one starts, and back to every 10 when it ends', async () => {
    let answer = aProcessList([])
    const page = pageOver({ 'GET /api/processes': () => ({ json: answer }) })
    renderHook(() => useProcesses(), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page, 'GET /api/processes')).toBe(1))
    answer = aProcessList([aRunningProcess()])
    await tick(PROCESS_IDLE_MS)
    expect(asked(page, 'GET /api/processes')).toBe(2)
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page, 'GET /api/processes')).toBe(3)
    answer = aProcessList([aProcess()])
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page, 'GET /api/processes')).toBe(4)
    await tick(PROCESS_FOLLOW_MS * 3)
    expect(asked(page, 'GET /api/processes')).toBe(4)
  })
})

describe('one process by its id', () => {
  it('is not asked for until there is an id', async () => {
    const page = pageOver({})
    renderHook(() => useProcess(null), { wrapper: page.wrapper })
    await tick(PROCESS_IDLE_MS)
    expect(page.server.asked()).toEqual([])
  })

  it('is read every second while it runs, with what it printed, and no more once it has ended', async () => {
    let answer = aProcessDetail({ ...aRunningProcess({ id: 'p7' }), output: 'Step 1 done.\n' })
    const page = pageOver({ 'GET /api/processes/p7': () => ({ json: answer }) })
    const { result } = renderHook(() => useProcess('p7'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.output).toBe('Step 1 done.\n'))
    answer = aProcessDetail({ ...aProcess({ id: 'p7' }), output: 'Step 1 done.\nAll done.\n' })
    await tick(PROCESS_FOLLOW_MS)
    expect(result.current.data?.output).toBe('Step 1 done.\nAll done.\n')
    expect(isRunning(result.current.data ?? aRunningProcess())).toBe(false)
    const before = asked(page, 'GET /api/processes/p7')
    await tick(PROCESS_FOLLOW_MS * 5)
    expect(asked(page, 'GET /api/processes/p7')).toBe(before)
  })
})
