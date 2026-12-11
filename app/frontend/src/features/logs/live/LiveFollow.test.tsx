import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../../api/polling'
import type { LiveLine } from '../../../api/live'
import { aLive, aRunning, printedLines } from '../../../test/live'
import { tick } from '../../../test/time'
import { openLive, waitForLog, watchTheFoot } from './test/livePage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

/** What the server answers over the next reads: each batch of lines is one read, and a process runs, so the log is read every second. */
function reads(...batches: LiveLine[][]) {
  const left = [...batches]
  return () => aLive({ running: [aRunning()], lines: left.shift() ?? [] })
}

/** The height of the lines, as the browser says it: what the box scrolls to to show the newest line. */
const heightOf = (pixels: number) => vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockReturnValue(pixels)

const jump = (words: string) => screen.queryByRole('button', { name: words })

describe('the lines follow the newest until the person scrolls up', () => {
  it('shows the newest line at the foot when the log is first read, and again when a line comes in', async () => {
    const height = heightOf(900)
    openLive({ live: reads(printedLines(1, 3), printedLines(4, 4)) })
    const box = await waitForLog()
    await vi.waitFor(() => expect(box.scrollTop).toBe(900))
    height.mockReturnValue(1200)
    await tick(PROCESS_FOLLOW_MS)
    expect(box.scrollTop).toBe(1200)
  })

  it('holds still when the person has scrolled up, and says how many lines came, in a button that goes back to the newest', async () => {
    const height = heightOf(900)
    const inView = watchTheFoot()
    openLive({ live: reads(printedLines(1, 3), printedLines(4, 5), printedLines(6, 6)) })
    const box = await waitForLog()
    await vi.waitFor(() => expect(screen.getAllByText(/^Printed line/)).toHaveLength(3))
    inView(false)
    box.scrollTop = 10
    height.mockReturnValue(1500)
    expect(jump('Jump to the latest')).toBeTruthy()
    await tick(PROCESS_FOLLOW_MS)
    expect(box.scrollTop).toBe(10)
    expect(jump('Jump to the latest (2 new)')).toBeTruthy()
    await tick(PROCESS_FOLLOW_MS)
    expect(box.scrollTop).toBe(10)
    expect(jump('Jump to the latest (3 new)')).toBeTruthy()
  })

  it('goes back to the newest line when the button is pressed, and follows again when the foot is in view', async () => {
    const height = heightOf(900)
    const inView = watchTheFoot()
    openLive({ live: reads(printedLines(1, 3), printedLines(4, 5), printedLines(6, 6)) })
    const box = await waitForLog()
    await vi.waitFor(() => expect(screen.getAllByText(/^Printed line/)).toHaveLength(3))
    inView(false)
    box.scrollTop = 10
    height.mockReturnValue(1500)
    await tick(PROCESS_FOLLOW_MS)
    fireEvent.click(screen.getByRole('button', { name: 'Jump to the latest (2 new)' }))
    expect(box.scrollTop).toBe(1500)
    inView(true)
    expect(jump('Jump to the latest (2 new)')).toBeNull()
    height.mockReturnValue(1800)
    await tick(PROCESS_FOLLOW_MS)
    expect(box.scrollTop).toBe(1800)
  })

  it('has no button while the person is at the foot', async () => {
    watchTheFoot()
    openLive({ live: reads(printedLines(1, 3)) })
    await waitForLog()
    expect(screen.queryByRole('button', { name: /^Jump to the latest/ })).toBeNull()
  })
})
