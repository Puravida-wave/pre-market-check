import { focusManager } from '@tanstack/react-query'
import { screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOLLOW_MS } from '../../../api/polling'
import { aLogs } from '../../../test/logRows'
import { aRunPipeline } from '../../../test/runSteps'
import { goTo } from '../../../test/open'
import { tick } from '../../../test/time'
import { watchTheFollow } from '../../../test/follow'
import type { Agents } from '../../../api/agents'
import { anAgents, anAgentsAtWork } from '../../../test/agents'
import { LOGS } from './test/nowPage'
import { atWork, main, part, showing, timesAsked } from './test/fleetPage'

// docs/dashboard/contract.md, Run: "While the agents or a recheck work it is read again every 2 seconds, with the part below, until the run ends." The
// team leads: ONE timer reads it, and the pipeline and the log are read with it. Nothing piles up, and nothing is read after the run or the screen ends.
const NAME = 'The team'
const READS = ['GET /api/agents', LOGS, 'GET /api/pipeline']

/** What the server answers now: a test changes it as the run goes on. */
const serving: { agents: Agents; atWork: boolean; slow: boolean } = { agents: anAgentsAtWork(5), atWork: true, slow: false }
const live = {
  // A slow answer is one that does not come in the time of the test: the reading is not answered.
  'GET /api/agents': () => ({ json: serving.agents, delayMs: serving.slow ? 60_000 : undefined }),
  'GET /api/pipeline': () => ({ json: serving.atWork ? atWork() : aRunPipeline() }),
  'GET /api/logs': () => ({ json: aLogs() }),
}

/** The cells of the lead's row, the first of the team: where it stands, its hand-overs, calls and refusals. */
const lead = () => {
  const [row] = part(NAME).getAllByRole('row').slice(1)
  if (row === undefined) throw new Error('The team has a lead.')
  return [...row.querySelectorAll('td')].map((cell) => cell.textContent)
}

async function opened(agents: Agents, working = true) {
  serving.agents = agents
  serving.atWork = working
  serving.slow = false
  const page = await showing({ agents, answers: live })
  await part(NAME).findByRole('table')
  return page
}

describe('Run: the team, while a run works', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => {
    focusManager.setFocused(undefined)
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('reads the team again every 2 seconds, and shows what the server now says', async () => {
    const page = await opened(anAgentsAtWork(5))
    expect(lead().slice(4, 7)).toEqual(['working', 'does not apply', '5'])
    const before = timesAsked(page, 'GET /api/agents')
    serving.agents = anAgentsAtWork(9)
    await tick(FOLLOW_MS - 500)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before)
    await tick(1000)
    expect(await screen.findByText('The Chief is working: 9 calls so far, 0 refused by the guard.')).toBeTruthy()
    expect(lead()[6]).toBe('9')
    expect(timesAsked(page, 'GET /api/agents')).toBe(before + 1)
  })

  it('reads it together with the log and the pipeline, by the one timer of the page', async () => {
    const running = watchTheFollow()
    const page = await opened(anAgentsAtWork(5))
    const before = READS.map((one) => timesAsked(page, one))
    await tick(FOLLOW_MS + 500)
    expect(READS.map((one) => timesAsked(page, one))).toEqual(before.map((count) => count + 1))
    expect(running()).toBe(1)
  })

  it('follows a recheck too, which works with no step of the pipeline at work, because the server says it is running', async () => {
    const page = await opened(anAgentsAtWork(5), false)
    const before = timesAsked(page, 'GET /api/agents')
    await tick(FOLLOW_MS + 500)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before + 1)
    await tick(FOLLOW_MS)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before + 2)
  })

  it('starts no second reading while the last is not answered', async () => {
    const page = await opened(anAgentsAtWork(5))
    const before = timesAsked(page, 'GET /api/agents')
    serving.slow = true
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before + 1)
  })

  it('asks the server nothing while the tab is hidden', async () => {
    const page = await opened(anAgentsAtWork(5))
    const before = timesAsked(page, 'GET /api/agents')
    focusManager.setFocused(false)
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before)
  })
})

describe('Run: the team, when the run ends', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => {
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('shows how every agent ended, reads once more with the run, and then no more, leaving no timer behind', async () => {
    const running = watchTheFollow()
    const page = await opened(anAgentsAtWork(5))
    serving.agents = anAgents()
    serving.atWork = false
    await tick(FOLLOW_MS + 500)
    expect(await screen.findByText(anAgents().sentence)).toBeTruthy()
    expect(lead()[4]).toBe('done')
    await waitFor(() => expect(running()).toBe(0))
    const settled = READS.map((one) => timesAsked(page, one))
    await tick(FOLLOW_MS * 4)
    expect(READS.map((one) => timesAsked(page, one))).toEqual(settled)
  })

  it('reads the team once for a run that is over, and does not follow it', async () => {
    const running = watchTheFollow()
    const page = await opened(anAgents(), false)
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, 'GET /api/agents')).toBe(1)
    expect(running()).toBe(0)
  })

  it('reads nothing more once the person has gone to another screen, and leaves no timer running', async () => {
    const running = watchTheFollow()
    const page = await opened(anAgentsAtWork(5))
    expect(running()).toBe(1)
    await goTo('#/sources')
    await waitFor(() => expect(running()).toBe(0))
    expect(main().queryByRole('region', { name: NAME })).toBeNull()
    const before = timesAsked(page, 'GET /api/agents')
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, 'GET /api/agents')).toBe(before)
  })
})
