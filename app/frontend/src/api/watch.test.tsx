import { ApiError } from '@shared/api/errors'
import { useQuery } from '@tanstack/react-query'
import { renderHook } from '@testing-library/react'
import { tick } from '../test/time'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pageOver } from '../test/page'
import type { Reply } from '../test/fakeServer'
import { keys } from './keys'
import { WATCH_MS } from './polling'
import { useServerWatch } from './watch'

const NOW = new Date('2026-12-10T08:00:00Z')

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(NOW)
})
afterEach(() => vi.useRealTimers())

/** A moment the page's clock said, which is the poll's time and at most the 1 ms that `tick` lets pass after it. */
const near = (moment: number | null, expected: number) => {
  expect(moment).toBeGreaterThanOrEqual(expected)
  expect(moment).toBeLessThanOrEqual(expected + 1)
}

/** A server whose version answers come from a script, one for each poll; the last repeats. */
function scripted(replies: Reply[]) {
  let at = 0
  return pageOver({ 'GET /api/version': () => replies[Math.min(at++, replies.length - 1)] ?? { json: { version: 'v0' } } })
}

const said = (version: string): Reply => ({ json: { version } })
const refused = (status: number, code: string, message: string): Reply => ({ status, json: { error: { code, message } } })

/** The watch, and one read of the desk that the watch must mark out of date when the day moves. */
function watching(page: ReturnType<typeof scripted>, options: Parameters<typeof useServerWatch>[0] = {}) {
  const read = vi.fn(() => Promise.resolve('read'))
  const view = renderHook(
    () => {
      useQuery({ queryKey: [...keys.desk, 'morning'], queryFn: read })
      return useServerWatch(options)
    },
    { wrapper: page.wrapper },
  )
  return { ...view, read }
}

describe('the watch of the server', () => {
  it('asks for the version of the day now, then every 3 seconds, with no query when no day is named', async () => {
    const page = scripted([said('v1')])
    watching(page, { day: 'practice' })
    await tick(0)
    await tick(WATCH_MS)
    await tick(WATCH_MS)
    expect(page.server.asked()).toEqual(Array(3).fill('GET /api/version?day=practice'))
    const unnamed = scripted([said('v1')])
    watching(unnamed)
    await tick(0)
    expect(unnamed.server.asked()).toEqual(['GET /api/version'])
  })

  it('does not ask again when a poll fails: the next poll is the retry', async () => {
    const page = scripted([refused(404, 'day_not_found', 'No such day.')])
    watching(page)
    await tick(WATCH_MS - 10)
    expect(page.server.asked()).toHaveLength(1)
    await tick(10)
    expect(page.server.asked()).toHaveLength(2)
  })

  it('reads the desk again when the version moved, and only then', async () => {
    const page = scripted([said('v1'), said('v1'), said('v2')])
    const { read } = watching(page)
    await tick(0)
    expect(read).toHaveBeenCalledTimes(1)
    await tick(WATCH_MS)
    expect(read).toHaveBeenCalledTimes(1)
    await tick(WATCH_MS)
    expect(read).toHaveBeenCalledTimes(2)
  })

  it('compares the first answer with the version of what the page already holds: a day that moved while the page was reading is read again', async () => {
    const page = scripted([said('v2')])
    const { read } = watching(page, { held: () => 'v1' })
    await tick(0)
    expect(read).toHaveBeenCalledTimes(2)
  })

  it('takes the first answer as the version to compare with when the page holds none', async () => {
    const page = scripted([said('v2')])
    const { read } = watching(page, { held: () => null })
    await tick(0)
    expect(read).toHaveBeenCalledTimes(1)
  })
})

describe('a server that cannot be reached', () => {
  it('is said once, at the page\'s own clock, and kept until it answers', async () => {
    const page = scripted([said('v1'), 'unreachable', 'unreachable', 'unreachable'])
    const { result } = watching(page)
    await tick(0)
    expect(result.current.lostAt).toBeNull()
    await tick(WATCH_MS)
    const lostAt = result.current.lostAt
    near(lostAt, NOW.getTime() + WATCH_MS)
    await tick(WATCH_MS)
    await tick(WATCH_MS)
    expect(result.current.lostAt).toBe(lostAt)
  })

  it('counts a server that fails (503) as lost', async () => {
    const page = scripted([said('v1'), refused(503, 'record_unwritable', 'The record cannot be written.')])
    const { result } = watching(page)
    await tick(WATCH_MS)
    expect(result.current.lostAt).not.toBeNull()
    expect(result.current.refusal).toBeNull()
  })

  it('is back when it answers: the loss is cleared, the time is said, and the desk is read again even though the version did not move', async () => {
    const page = scripted([said('v1'), 'unreachable', said('v1')])
    const { result, read } = watching(page)
    await tick(WATCH_MS)
    expect(result.current.lostAt).not.toBeNull()
    await tick(WATCH_MS)
    expect(result.current.lostAt).toBeNull()
    near(result.current.backAt, NOW.getTime() + 2 * WATCH_MS + 1)
    expect(read).toHaveBeenCalledTimes(2)
  })
})

describe('a refusal of the poll', () => {
  it('is the server\'s sentence, word for word, and is not a lost server', async () => {
    const sentence = 'That day is not one of this desk\'s days. Pick one from the list.'
    const page = scripted([refused(404, 'day_not_found', sentence)])
    const { result } = watching(page, { day: 'nonsense' })
    await tick(0)
    expect(result.current.refusal).toBe(sentence)
    expect(result.current.lostAt).toBeNull()
  })

  it('is taken away when the server answers', async () => {
    const page = scripted([refused(404, 'day_not_found', 'No such day.'), said('v1')])
    const { result } = watching(page)
    await tick(0)
    expect(result.current.refusal).toBe('No such day.')
    await tick(WATCH_MS)
    expect(result.current.refusal).toBeNull()
  })

  it('is an ApiError of the shared client, with the status and the code the server gave', async () => {
    const page = scripted([refused(404, 'day_not_found', 'No such day.')])
    watching(page)
    await tick(0)
    const state = page.client.getQueryState(keys.version(undefined))
    expect(state?.error).toBeInstanceOf(ApiError)
    expect(state?.error).toMatchObject({ status: 404, code: 'day_not_found' })
  })
})
