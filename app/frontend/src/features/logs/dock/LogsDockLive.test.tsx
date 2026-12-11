import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { LiveLine } from '../../../api/live'
import { PROCESS_FOLLOW_MS } from '../../../api/polling'
import { aLive, aLiveLine, aRunning } from '../../../test/live'
import { tick } from '../../../test/time'
import { beside, findLines, liveReads, NARROW, waitForDock } from './test/dockPage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

const line = (id: string, text: string): LiveLine => aLiveLine({ id, source: 'output', process: 'p1', text })

/** What the server answers over the next reads, a batch of lines for each, while a process runs. */
function reads(...batches: LiveLine[][]) {
  const left = [...batches]
  return () => aLive({ running: [aRunning()], lines: left.shift() ?? [] })
}

describe('the Logs sidebar follows the day while a process runs', () => {
  it('reads again every second while a process runs, and a line that came in is added at the foot', async () => {
    const page = beside(reads([line('a', 'Printed the first line.')], [line('b', 'Printed the second line.')]))
    await waitForDock()
    const lines = await findLines()
    expect(lines.getByText('Printed the first line.')).toBeTruthy()
    expect(liveReads(page)).toHaveLength(1)
    await tick(PROCESS_FOLLOW_MS)
    expect(liveReads(page)).toHaveLength(2)
    expect(screen.getByText('Printed the second line.')).toBeTruthy()
  })

  it('reads nothing while it is collapsed, whatever runs', async () => {
    const page = beside(reads([line('a', 'Printed the first line.')]), { width: NARROW })
    await waitForDock()
    await tick(PROCESS_FOLLOW_MS * 4)
    expect(liveReads(page)).toEqual([])
  })
})
