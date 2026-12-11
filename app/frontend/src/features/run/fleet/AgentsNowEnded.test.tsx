import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOLLOW_MS } from '../../../api/polling'
import { aLogs } from '../../../test/logRows'
import { aRunPipeline } from '../../../test/runSteps'
import { goTo } from '../../../test/open'
import { tick } from '../../../test/time'
import { anAgents, anAgentsAtWork } from '../../../test/agents'
import { EARLIER, FIRST_RUN, live, LOGS, NAME, READ, REFUSED, rowsOf, serving, LATER, THIS_RUN_ENDED, withRows } from './test/nowPage'
import { refusal } from '../../../test/refusal'
import { atWork, main, part, showing, timesAsked } from './test/fleetPage'

describe('Run: what the agents did, when they stop', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.agents = anAgentsAtWork(3)
    serving.pipeline = atWork()
  })
  afterEach(() => vi.useRealTimers())

  it('keeps the rows of the run and says how it ended, in the server\'s words, and then reads no more', async () => {
    serving.logs = withRows([READ])
    const page = await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(READ.text)
    serving.agents = anAgents()
    serving.pipeline = aRunPipeline()
    serving.logs = withRows([READ, REFUSED, LATER], [FIRST_RUN, THIS_RUN_ENDED])
    await tick(FOLLOW_MS + 500)
    expect(await part(NAME).findByText('How it ended: stopped. A person stopped it.')).toBeTruthy()
    expect(rowsOf().map((one) => within(one).getAllByRole('cell')[2]?.textContent)).toEqual([LATER.text, REFUSED.text, READ.text])
    expect(part(NAME).queryByText(/reads the log again/)).toBeNull()
    const settled = timesAsked(page, LOGS)
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, LOGS)).toBe(settled)
  })

  it('shows the last run when the page is opened after it ended: its rows, and how it ended', async () => {
    serving.logs = withRows([EARLIER, READ], [FIRST_RUN])
    serving.agents = anAgents()
    serving.pipeline = aRunPipeline()
    const page = await showing({ agents: serving.agents, answers: live })
    expect(await part(NAME).findByText('How it ended: done.')).toBeTruthy()
    expect(rowsOf().map((one) => within(one).getAllByRole('cell')[2]?.textContent)).toEqual([EARLIER.text])
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, LOGS)).toBe(1)
  })

  it('says that the agents have not run for the day when no run was recorded and no call was made', async () => {
    serving.logs = withRows([], [])
    serving.agents = anAgents()
    serving.pipeline = aRunPipeline()
    await showing({ agents: serving.agents, answers: live })
    expect(await part(NAME).findByText('The agents have not run for this day.')).toBeTruthy()
    expect(part(NAME).queryByRole('table')).toBeNull()
  })

  it('says that how a run ended is not recorded when there are calls and no record of a run', async () => {
    serving.logs = withRows([READ], [])
    serving.agents = anAgents()
    serving.pipeline = aRunPipeline()
    await showing({ agents: serving.agents, answers: live })
    expect(await part(NAME).findByText('How it ended: not recorded.')).toBeTruthy()
    expect(rowsOf()).toHaveLength(1)
  })

  it('says that the log could not be read, in the server\'s words, and the rest of the screen stands', async () => {
    await showing({ answers: { 'GET /api/logs': refusal(404, 'The log is not there.') } })
    await waitFor(() => expect(part(NAME).getByText(/^The log of the agents could not be read: The log is not there\./)).toBeTruthy())
    expect(main().getByRole('region', { name: 'The team' })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'The run did not load' })).toBeNull()
  })
})

describe('Run: what the agents did, when the runs could not be read', () => {
  it('says so in the server\'s sentence, and neither says how it ended nor that the agents have not run', async () => {
    await showing({ logs: aLogs({ agent_runs: null, problems: [{ part: 'agent_runs', sentence: 'The record of the runs is damaged.' }] }) })
    expect(await part(NAME).findByText('The record of the runs is damaged.')).toBeTruthy()
    expect(part(NAME).queryByText(/How it ended/)).toBeNull()
    expect(part(NAME).queryByText('The agents have not run for this day.')).toBeNull()
  })
})

describe('Run: leaving the screen ends the reading', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.agents = anAgentsAtWork(3)
    serving.pipeline = atWork()
    serving.logs = withRows([READ])
  })
  afterEach(() => vi.useRealTimers())

  it('reads nothing more once the person has gone to another screen', async () => {
    const page = await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(READ.text)
    await goTo('#/sources')
    await waitFor(() => expect(main().queryByRole('region', { name: NAME })).toBeNull())
    const before = [LOGS, 'GET /api/agents'].map((one) => timesAsked(page, one))
    await tick(FOLLOW_MS * 4)
    expect([LOGS, 'GET /api/agents'].map((one) => timesAsked(page, one))).toEqual(before)
  })
})
