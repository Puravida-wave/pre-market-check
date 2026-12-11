import { QueryClient, QueryClientProvider, focusManager, useQuery } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tick } from '../test/time'
import { FOLLOW_MS, whileOn } from './polling'

interface Run {
  working: boolean
}

describe('a read that follows a run', () => {
  it('is read again every 2 seconds', () => {
    expect(FOLLOW_MS).toBe(2000)
  })

  it('has no interval before the first answer, and none when the answer says nothing works', () => {
    const interval = whileOn<Run>((run) => run.working)
    expect(interval({ state: { data: undefined } })).toBe(false)
    expect(interval({ state: { data: { working: false } } })).toBe(false)
  })

  it('has the interval while the answer says a run works', () => {
    const interval = whileOn<Run>((run) => run.working)
    expect(interval({ state: { data: { working: true } } })).toBe(FOLLOW_MS)
  })
})

describe('over time, in a page', () => {
  let client: QueryClient
  let answers: boolean[]
  const reads = vi.fn()

  function Follow() {
    useQuery({
      queryKey: ['run'],
      queryFn: (): Promise<Run> => {
        reads()
        return Promise.resolve({ working: answers.shift() ?? false })
      },
      refetchInterval: whileOn<Run>((run) => run.working),
    })
    return null
  }

  const inPage = (children: ReactNode) => render(<QueryClientProvider client={client}>{children}</QueryClientProvider>)
  
  beforeEach(() => {
    vi.useFakeTimers()
    client = new QueryClient({ defaultOptions: { queries: { networkMode: 'always', staleTime: Infinity, retry: false } } })
    reads.mockClear()
  })
  afterEach(() => {
    client.clear()
    focusManager.setFocused(undefined)
    vi.useRealTimers()
  })

  it('reads again every 2 seconds while the run works and stops when it ends', async () => {
    answers = [true, true, true, false]
    inPage(<Follow />)
    await tick(0)
    expect(reads).toHaveBeenCalledTimes(1)
    await tick(FOLLOW_MS)
    await tick(FOLLOW_MS)
    await tick(FOLLOW_MS)
    expect(reads).toHaveBeenCalledTimes(4)
    await tick(60_000)
    expect(reads).toHaveBeenCalledTimes(4)
  })

  it('reads once and never again when no run works', async () => {
    answers = [false]
    inPage(<Follow />)
    await tick(60_000)
    expect(reads).toHaveBeenCalledTimes(1)
  })

  it('asks the server nothing while the tab is hidden', async () => {
    answers = [true, true, true, true, true, true]
    inPage(<Follow />)
    await tick(0)
    focusManager.setFocused(false)
    await tick(10 * FOLLOW_MS)
    expect(reads).toHaveBeenCalledTimes(1)
    focusManager.setFocused(true)
    await tick(FOLLOW_MS)
    expect(reads.mock.calls.length).toBeGreaterThan(1)
  })
})
