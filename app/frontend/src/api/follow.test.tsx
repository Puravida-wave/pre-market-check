import { QueryClient, QueryClientProvider, focusManager, useQuery } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tick } from '../test/time'
import { watchTheFollow } from '../test/follow'
import { FOLLOW_SECONDS, useReadAlong } from './follow'
import { FOLLOW_MS, whileOn } from './polling'

interface Run {
  working: boolean
}

const LEAD = ['desk', 'lead'] as const
const ALONG = ['desk', 'along'] as const

describe('how often a followed run is read again, in words', () => {
  it('says the seconds of the milliseconds of one interval', () => {
    expect(FOLLOW_SECONDS * 1000).toBe(FOLLOW_MS)
  })
})

describe('reading other things with a run', () => {
  let client: QueryClient
  let answers: boolean[]
  /** The answers of the lead that are not given yet: a reading that has been started and not answered. */
  let unanswered: Array<() => void>
  let hold: boolean
  const reads = { lead: vi.fn(), along: vi.fn() }

  /** The lead says whether the run works; the other read has its own query and no interval. */
  function Following({ alongToo = true }: { alongToo?: boolean }) {
    const lead = useQuery({
      queryKey: LEAD,
      queryFn: (): Promise<Run> => {
        reads.lead()
        const run = { working: answers.shift() ?? false }
        if (!hold) return Promise.resolve(run)
        return new Promise((resolve) => unanswered.push(() => resolve(run)))
      },
      refetchInterval: whileOn<Run>((run) => run.working),
    })
    useQuery({
      queryKey: ALONG,
      queryFn: () => {
        reads.along()
        return Promise.resolve('along')
      },
      enabled: alongToo,
    })
    useReadAlong(lead, (run) => run.working, [ALONG])
    return null
  }

  const inPage = (children: React.ReactNode) => render(<QueryClientProvider client={client}>{children}</QueryClientProvider>)

  beforeEach(() => {
    vi.useFakeTimers()
    // The page's own defaults that matter here: a read stays current until told otherwise, and the local server is reached whatever the network says.
    client = new QueryClient({ defaultOptions: { queries: { networkMode: 'always', staleTime: Infinity, retry: false } } })
    reads.lead.mockClear()
    reads.along.mockClear()
    unanswered = []
    hold = false
  })
  afterEach(() => {
    client.clear()
    focusManager.setFocused(undefined)
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('reads the other read each time the lead is read again, by the one timer of the lead', async () => {
    const running = watchTheFollow()
    answers = [true, true, true, true]
    inPage(<Following />)
    await tick(0)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([1, 1])
    await tick(FOLLOW_MS)
    await tick(FOLLOW_MS)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([3, 3])
    expect(running()).toBe(1)
  })

  it('does not read the other read a second time for the first answer: the screen has read it for itself', async () => {
    answers = [true, true]
    inPage(<Following />)
    await tick(0)
    expect(reads.along).toHaveBeenCalledTimes(1)
  })

  it('reads the other read once more when the run ends, so that what is on screen is how it ended, and then nothing more', async () => {
    const running = watchTheFollow()
    answers = [true, true, false]
    inPage(<Following />)
    await tick(0)
    await tick(FOLLOW_MS)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([2, 2])
    await tick(FOLLOW_MS)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([3, 3])
    expect(running()).toBe(0)
    await tick(60_000)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([3, 3])
  })

  it('reads each once, and starts no timer, when no run works', async () => {
    const running = watchTheFollow()
    answers = [false]
    inPage(<Following />)
    await tick(60_000)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([1, 1])
    expect(running()).toBe(0)
  })

  it('starts no second reading of the lead while the last is not answered, and reads the other read only after the lead is answered', async () => {
    answers = [true, true, true, true, true, true]
    inPage(<Following />)
    await tick(0)
    hold = true
    await tick(FOLLOW_MS)
    await tick(FOLLOW_MS * 3)
    expect(reads.lead).toHaveBeenCalledTimes(2)
    expect(unanswered).toHaveLength(1)
    expect(reads.along).toHaveBeenCalledTimes(1)
    unanswered.forEach((answer) => answer())
    await tick(0)
    expect(reads.along).toHaveBeenCalledTimes(2)
  })

  it('asks the server nothing while the tab is hidden', async () => {
    answers = [true, true, true, true, true, true]
    inPage(<Following />)
    await tick(0)
    focusManager.setFocused(false)
    await tick(10 * FOLLOW_MS)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([1, 1])
    focusManager.setFocused(true)
    await tick(FOLLOW_MS)
    expect(reads.lead.mock.calls.length).toBeGreaterThan(1)
    expect(reads.along.mock.calls.length).toBeGreaterThan(1)
  })

  it('reads nothing more once the screen is left, and leaves no timer behind', async () => {
    const running = watchTheFollow()
    answers = [true, true, true, true, true, true]
    const { unmount } = inPage(<Following />)
    await tick(0)
    expect(running()).toBe(1)
    unmount()
    expect(running()).toBe(0)
    await tick(10 * FOLLOW_MS)
    expect([reads.lead.mock.calls.length, reads.along.mock.calls.length]).toEqual([1, 1])
  })

  it('does not read a read that nothing on screen is using', async () => {
    answers = [true, true, true]
    inPage(<Following alongToo={false} />)
    await tick(0)
    await tick(FOLLOW_MS)
    await tick(FOLLOW_MS)
    expect(reads.lead.mock.calls.length).toBe(3)
    expect(reads.along).not.toHaveBeenCalled()
  })
})
