import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { BATCH_MS, chunksOf, createInputBatcher } from './inputBatcher'

/** Half of a two-part character, with the other half missing. */
const LONE_HALF = /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('the terminal input batcher', () => {
  it('sends the keys typed within one batch as a single request, in order', async () => {
    const send = vi.fn(async (_data: string) => undefined)
    const input = createInputBatcher(send)
    for (const key of 'ls -la') input.push(key)
    expect(send).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    expect(send).toHaveBeenCalledTimes(1)
    expect(send).toHaveBeenCalledWith('ls -la')
  })

  it('waits between 10 and 20 ms, counted from the first key of a batch', async () => {
    expect(BATCH_MS).toBeGreaterThanOrEqual(10)
    expect(BATCH_MS).toBeLessThanOrEqual(20)
    const send = vi.fn(async (_data: string) => undefined)
    const input = createInputBatcher(send)
    input.push('a')
    await vi.advanceTimersByTimeAsync(BATCH_MS - 1)
    input.push('b')
    await vi.advanceTimersByTimeAsync(1)
    expect(send).toHaveBeenCalledWith('ab')
    input.push('c')
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    expect(send.mock.calls.map((c) => c[0])).toEqual(['ab', 'c'])
  })

  it('does not start a request until the one before has answered, so a fast typist is never reordered', async () => {
    const answers: (() => void)[] = []
    const send = vi.fn((_data: string) => new Promise<void>((resolve) => answers.push(resolve)))
    const input = createInputBatcher(send)
    input.push('first')
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    input.push('second')
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    expect(send).toHaveBeenCalledTimes(1)
    answers[0]!()
    await vi.advanceTimersByTimeAsync(0)
    expect(send.mock.calls.map((c) => c[0])).toEqual(['first', 'second'])
  })

  it('sends at once when flushed, and sends nothing when nothing waits', async () => {
    const send = vi.fn(async (_data: string) => undefined)
    const input = createInputBatcher(send)
    input.flush()
    expect(send).not.toHaveBeenCalled()
    input.push('claude\r')
    input.flush()
    await vi.advanceTimersByTimeAsync(0)
    expect(send).toHaveBeenCalledWith('claude\r')
    await vi.advanceTimersByTimeAsync(BATCH_MS * 2)
    expect(send).toHaveBeenCalledTimes(1)
  })

  it('keeps going after a request fails', async () => {
    const send = vi.fn(async (data: string) => {
      if (data === 'a') throw new Error('network')
    })
    const input = createInputBatcher(send)
    input.push('a')
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    input.push('b')
    await vi.advanceTimersByTimeAsync(BATCH_MS)
    expect(send.mock.calls.map((c) => c[0])).toEqual(['a', 'b'])
  })
})

describe('a long paste', () => {
  it('is cut so that no request goes over the 64 KB the server takes', () => {
    const text = 'x'.repeat(40_000)
    const parts = chunksOf(text)
    expect(parts.length).toBeGreaterThan(1)
    expect(parts.join('')).toBe(text)
    for (const part of parts) expect(new TextEncoder().encode(part).length).toBeLessThanOrEqual(64 * 1024)
  })

  it('is never cut between the two halves of one character', () => {
    const text = '😀'.repeat(20_000)
    const parts = chunksOf(text)
    expect(parts.join('')).toBe(text)
    for (const part of parts) {
      expect(new TextEncoder().encode(part).length).toBeLessThanOrEqual(64 * 1024)
      expect(part).not.toMatch(LONE_HALF)
    }
  })
})
