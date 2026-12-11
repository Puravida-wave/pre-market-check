import { renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aLive, aLiveLine, aRunning, badCursor, printedLines } from '../test/live'
import { pageOver } from '../test/page'
import { tick } from '../test/time'
import { useLive, type Entry } from './live'
import { PROCESS_FOLLOW_MS, PROCESS_IDLE_MS } from './polling'

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  window.history.replaceState(null, '', '/')
})
afterEach(() => vi.useRealTimers())

const asked = (page: ReturnType<typeof pageOver>) => page.server.asked()
const texts = (entries: readonly Entry[] | undefined) => entries?.map((entry) => (entry.kind === 'line' ? entry.line.text : entry.kind))

describe('the live log is read once, then from where it stood', () => {
  it('asks for the day it is given with no `after`, and holds what the server answered', async () => {
    const live = aLive({ cursor: 'c1', lines: [aLiveLine({ text: 'Read the data.' })] })
    const page = pageOver({ 'GET /api/live': { json: live } })
    const { result } = renderHook(() => useLive('best_case'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(texts(result.current.data?.entries)).toEqual(['Read the data.']))
    expect(asked(page)).toEqual(['GET /api/live?day=best_case'])
  })

  it('asks for no day when none is given, and the server then means the day the desk opened on', async () => {
    const page = pageOver({ 'GET /api/live': { json: aLive() } })
    renderHook(() => useLive(undefined), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page)).toEqual(['GET /api/live']))
  })

  it('asks again with `after` set to the last cursor, and adds the new lines under the old ones', async () => {
    const answers = [aLive({ cursor: 'c1', lines: printedLines(1, 2) }), aLive({ cursor: 'c2', lines: printedLines(3, 4) })]
    const page = pageOver({ 'GET /api/live': () => ({ json: answers.shift() ?? aLive() }) })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(texts(result.current.data?.entries)).toHaveLength(2))
    await tick(PROCESS_IDLE_MS)
    expect(asked(page)).toEqual(['GET /api/live?day=practice', 'GET /api/live?day=practice&after=c1'])
    expect(texts(result.current.data?.entries)).toEqual(['Printed line 1.', 'Printed line 2.', 'Printed line 3.', 'Printed line 4.'])
    expect(result.current.data?.cursor).toBe('c2')
  })

  it('does not hold a line twice when the server gives one it gave before', async () => {
    const answers = [aLive({ cursor: 'c1', lines: printedLines(1, 2) }), aLive({ cursor: 'c2', lines: printedLines(2, 3) })]
    const page = pageOver({ 'GET /api/live': () => ({ json: answers.shift() ?? aLive() }) })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(texts(result.current.data?.entries)).toHaveLength(2))
    await tick(PROCESS_IDLE_MS)
    expect(texts(result.current.data?.entries)).toEqual(['Printed line 1.', 'Printed line 2.', 'Printed line 3.'])
  })

  it('says what is running and what the server could not read as the last read said it, not as an earlier one did', async () => {
    const problem = { part: 'guard', sentence: 'The guard log could not be read.' }
    const answers = [aLive({ running: [aRunning()], problems: [problem] }), aLive({ cursor: 'c2', running: [], problems: [] })]
    const page = pageOver({ 'GET /api/live': () => ({ json: answers.shift() ?? aLive() }) })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.running).toHaveLength(1))
    expect(result.current.data?.problems).toEqual([problem])
    await tick(PROCESS_FOLLOW_MS)
    expect(result.current.data?.running).toEqual([])
    expect(result.current.data?.problems).toEqual([])
  })
})

describe('the live log follows while a process runs and slowly when none does', () => {
  it('reads every second while the answer says a process runs', async () => {
    const page = pageOver({ 'GET /api/live': { json: aLive({ running: [aRunning()] }) } })
    renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page)).toHaveLength(1))
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page)).toHaveLength(2)
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page)).toHaveLength(3)
  })

  it('reads every 10 seconds when none runs, and no sooner', async () => {
    const page = pageOver({ 'GET /api/live': { json: aLive() } })
    renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page)).toHaveLength(1))
    await tick(PROCESS_IDLE_MS - PROCESS_FOLLOW_MS)
    expect(asked(page)).toHaveLength(1)
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page)).toHaveLength(2)
  })

  it('speeds up when a process starts and slows down when it has ended', async () => {
    let running = false
    const page = pageOver({ 'GET /api/live': () => ({ json: aLive({ running: running ? [aRunning()] : [] }) }) })
    renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(asked(page)).toHaveLength(1))
    running = true
    await tick(PROCESS_IDLE_MS)
    await tick(PROCESS_FOLLOW_MS)
    expect(asked(page)).toHaveLength(3)
    running = false
    await tick(PROCESS_FOLLOW_MS)
    await tick(PROCESS_FOLLOW_MS * 3)
    expect(asked(page)).toHaveLength(4)
  })
})

describe('the live log keeps a bounded number of lines and says what it let go', () => {
  it('keeps the newest 2000 and drops the oldest when more than that have come', async () => {
    const answers = [aLive({ cursor: 'c1', lines: printedLines(1, 1500) }), aLive({ cursor: 'c2', lines: printedLines(1501, 2100) })]
    const page = pageOver({ 'GET /api/live': () => ({ json: answers.shift() ?? aLive() }) })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.entries).toHaveLength(1500))
    await tick(PROCESS_IDLE_MS)
    const held = texts(result.current.data?.entries)
    expect(held).toHaveLength(2000)
    expect(held?.[0]).toBe('Printed line 101.')
    expect(held?.at(-1)).toBe('Printed line 2100.')
  })

  it('puts one line before the new ones that says how many the server let go, when it says it let some go', async () => {
    const answers = [aLive({ cursor: 'c1', lines: printedLines(1, 2) }), aLive({ cursor: 'c2', missed: 7, lines: printedLines(10, 11) })]
    const page = pageOver({ 'GET /api/live': () => ({ json: answers.shift() ?? aLive() }) })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.entries).toHaveLength(2))
    await tick(PROCESS_IDLE_MS)
    expect(texts(result.current.data?.entries)).toEqual(['Printed line 1.', 'Printed line 2.', 'let-go', 'Printed line 10.', 'Printed line 11.'])
    expect(result.current.data?.entries[2]).toMatchObject({ kind: 'let-go', count: 7 })
  })

  it('says nothing of lines let go when it let none go', async () => {
    const page = pageOver({ 'GET /api/live': { json: aLive({ lines: printedLines(1, 2), missed: 0 }) } })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.entries).toHaveLength(2))
    expect(result.current.data?.entries.some((entry) => entry.kind === 'let-go')).toBe(false)
  })
})

describe('the live log starts again when it must', () => {
  it('asks again with no `after` when the server does not know the cursor, and holds only what that read gave', async () => {
    const answers = [{ json: aLive({ cursor: 'c1', lines: printedLines(1, 2) }) }, badCursor, { json: aLive({ cursor: 'c9', lines: printedLines(5, 6) }) }]
    const page = pageOver({ 'GET /api/live': () => answers.shift() ?? { json: aLive() } })
    const { result } = renderHook(() => useLive('practice'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.data?.entries).toHaveLength(2))
    await tick(PROCESS_IDLE_MS)
    expect(asked(page)).toEqual(['GET /api/live?day=practice', 'GET /api/live?day=practice&after=c1', 'GET /api/live?day=practice'])
    expect(texts(result.current.data?.entries)).toEqual(['Printed line 5.', 'Printed line 6.'])
    expect(result.current.data?.cursor).toBe('c9')
  })

  it('starts fresh for another day: nothing of the first day is held, and its cursor is not sent', async () => {
    const page = pageOver({ 'GET /api/live': (seen) => ({ json: aLive({ cursor: 'c1', lines: [aLiveLine({ text: seen.url })] }) }) })
    const { result, rerender } = renderHook(({ day }) => useLive(day), { wrapper: page.wrapper, initialProps: { day: 'practice' } })
    await vi.waitFor(() => expect(texts(result.current.data?.entries)).toEqual(['/api/live?day=practice']))
    rerender({ day: 'best_case' })
    await vi.waitFor(() => expect(texts(result.current.data?.entries)).toEqual(['/api/live?day=best_case']))
    expect(asked(page)).toEqual(['GET /api/live?day=practice', 'GET /api/live?day=best_case'])
  })

  it('does not start again for any other refusal: the server\'s sentence is what the reader says', async () => {
    const page = pageOver({ 'GET /api/live': { status: 404, json: { error: { code: 'not_found', message: 'There is no such day.' } } } })
    const { result } = renderHook(() => useLive('nowhere'), { wrapper: page.wrapper })
    await vi.waitFor(() => expect(result.current.error?.message).toBe('There is no such day.'))
    expect(asked(page)).toEqual(['GET /api/live?day=nowhere'])
  })
})
