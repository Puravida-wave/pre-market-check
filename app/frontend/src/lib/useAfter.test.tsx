import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useAfter } from './useAfter'

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('a state that counts only once it has lasted', () => {
  it('is false while the state is off, and false until it has lasted as long as asked', () => {
    const read = renderHook(({ on }) => useAfter(on, 600), { initialProps: { on: false } })
    expect(read.result.current).toBe(false)
    read.rerender({ on: true })
    act(() => vi.advanceTimersByTime(599))
    expect(read.result.current).toBe(false)
    act(() => vi.advanceTimersByTime(1))
    expect(read.result.current).toBe(true)
  })

  it('is false again as soon as the state ends, and counts from the start when it begins again', () => {
    const read = renderHook(({ on }) => useAfter(on, 600), { initialProps: { on: true } })
    act(() => vi.advanceTimersByTime(600))
    expect(read.result.current).toBe(true)
    read.rerender({ on: false })
    expect(read.result.current).toBe(false)
    read.rerender({ on: true })
    expect(read.result.current).toBe(false)
    act(() => vi.advanceTimersByTime(600))
    expect(read.result.current).toBe(true)
  })

  it('is never true for a state that was over before it lasted', () => {
    const read = renderHook(({ on }) => useAfter(on, 600), { initialProps: { on: true } })
    act(() => vi.advanceTimersByTime(300))
    read.rerender({ on: false })
    act(() => vi.advanceTimersByTime(1000))
    expect(read.result.current).toBe(false)
  })
})
