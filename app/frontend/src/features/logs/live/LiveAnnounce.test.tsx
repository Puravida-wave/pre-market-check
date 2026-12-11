import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../../api/polling'
import { aLive, aRunning, printedLines } from '../../../test/live'
import { tick } from '../../../test/time'
import { ANNOUNCE_MS } from './useAnnouncement'
import { log, openLive, waitForLog } from './test/livePage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

/** A line a second: each read of the log gives the next one. */
function aLineASecond() {
  let line = 0
  return () => {
    line += 1
    return aLive({ running: [aRunning()], lines: printedLines(line, line) })
  }
}

describe('the lines region is a log that a screen reader is not flooded by', () => {
  it('is a log with a name, a polite live region, and a stop in the tab order so that the keyboard can scroll it', async () => {
    openLive({ live: aLive({ lines: printedLines(1, 3) }) })
    const region = await waitForLog()
    expect(region.getAttribute('aria-live')).toBe('polite')
    expect(region.tabIndex).toBe(0)
  })

  it('does not read a line out as it comes: the lines are in a part of the log that is not live, and the log is told what is new instead', async () => {
    openLive({ live: aLive({ lines: printedLines(1, 3) }) })
    await waitForLog()
    expect(screen.getByText('Printed line 2.').closest('[aria-live]')?.getAttribute('aria-live')).toBe('off')
  })

  it('says nothing of the lines that are there when the log is first read: they are not news', async () => {
    openLive({ live: aLive({ lines: printedLines(1, 3) }) })
    await waitForLog()
    await tick(ANNOUNCE_MS * 2)
    expect(log().queryByText(/new line/)).toBeNull()
  })

  it('says, at most every 5 seconds, how many lines are new and the newest of them, however many reads came between', async () => {
    openLive({ live: aLineASecond() })
    await waitForLog()
    await tick(PROCESS_FOLLOW_MS * 3)
    expect(log().queryByText(/new line/)).toBeNull()
    await tick(ANNOUNCE_MS - PROCESS_FOLLOW_MS * 3)
    const said = /^(\d) new lines?\. Latest: Printed line (\d)\.$/.exec(log().getByText(/new lines?\. Latest/).textContent)
    expect(said).not.toBeNull()
    expect(Number(said?.[2])).toBe(Number(said?.[1]) + 1)
    expect(Number(said?.[1])).toBeGreaterThan(3)
  })

  it('says it once: when nothing new came after it, the log is told nothing more', async () => {
    const lines = [aLive({ lines: printedLines(1, 1) }), aLive({ lines: printedLines(2, 2) })]
    openLive({ live: () => lines.shift() ?? aLive() })
    await waitForLog()
    await tick(ANNOUNCE_MS * 3)
    expect(log().getAllByText(/new line/)).toHaveLength(1)
    expect(log().getByText('1 new line. Latest: Printed line 2.')).toBeTruthy()
  })
})
