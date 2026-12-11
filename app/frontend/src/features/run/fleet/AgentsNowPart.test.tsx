import { focusManager } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOLLOW_MS } from '../../../api/polling'
import { aLogs } from '../../../test/logRows'
import { tick } from '../../../test/time'
import { anAgentsAtWork } from '../../../test/agents'
import { call, EARLIER, live, LATER, LOGS, NAME, READ, REFUSED, serving, textOfRows, withRows } from './test/nowPage'
import { atWork, part, showing, timesAsked } from './test/fleetPage'

describe('Run: what the agents are doing now, while they work', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.agents = anAgentsAtWork(3)
    serving.pipeline = atWork()
  })
  afterEach(() => {
    focusManager.setFocused(undefined)
    vi.useRealTimers()
  })

  it('shows the calls since the run started, newest first as the server gives them, with the time, who, what it did and what the guard said', async () => {
    serving.logs = withRows([EARLIER, READ, REFUSED])
    await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(READ.text)
    expect(textOfRows()).toEqual([
      ['21:51:00', 'AI Chief', REFUSED.text, 'Refused. Only a named person approves.'],
      ['21:50:00', 'AI Chief', READ.text, 'allowed'],
    ])
    expect(part(NAME).queryByText(EARLIER.text)).toBeNull()
  })

  it('says that the agents are working and that it reads again every 2 seconds, and says when no call has been made yet', async () => {
    serving.logs = withRows([EARLIER])
    await showing({ agents: serving.agents, answers: live })
    expect(await part(NAME).findByText('The agents are working. This part reads the log again every 2 seconds until they stop.')).toBeTruthy()
    expect(part(NAME).getByText('The agents have made no call in this run yet.')).toBeTruthy()
    expect(part(NAME).queryByRole('table')).toBeNull()
  })

  it('reads the log again every 2 seconds, and shows a call that was made in between', async () => {
    serving.logs = withRows([READ])
    const page = await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(READ.text)
    const before = timesAsked(page, LOGS)
    serving.logs = withRows([READ, LATER])
    await tick(FOLLOW_MS - 500)
    expect(timesAsked(page, LOGS)).toBe(before)
    await tick(1000)
    expect(await part(NAME).findByText(LATER.text)).toBeTruthy()
    expect(timesAsked(page, LOGS)).toBe(before + 1)
    await tick(FOLLOW_MS)
    expect(timesAsked(page, LOGS)).toBe(before + 2)
  })

  it('says that the runs could not be read, in the server\'s sentence, and draws no call, when it cannot tell which calls are this run\'s', async () => {
    serving.logs = aLogs({ timeline: [READ], agent_runs: null, problems: [{ part: 'agent_runs', sentence: 'The record of the runs is damaged.' }] })
    await showing({ agents: serving.agents, answers: live })
    expect(await part(NAME).findByText('The record of the runs is damaged.')).toBeTruthy()
    expect(part(NAME).queryByText(READ.text)).toBeNull()
    expect(part(NAME).queryByText('The agents have made no call in this run yet.')).toBeNull()
  })

  it('asks the server for the log newest first, and puts the newest call at the top without turning the rows over', async () => {
    serving.logs = withRows([READ, LATER])
    const page = await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(LATER.text)
    expect(page.server.asked()).toContain(LOGS)
    expect(page.server.asked()).not.toContain('GET /api/logs')
    expect(textOfRows().map((cells) => cells[2])).toEqual([LATER.text, READ.text])
  })

  it('stays on its first page while rows are added: the newest call is the one on top, and the older ones go down', async () => {
    const many = Array.from({ length: 30 }, (_, at) => call(at + 10, `2026-12-01T21:${String(at + 20).padStart(2, '0')}:00Z`, `ran call ${at + 1}`, 'allowed'))
    serving.logs = withRows(many.slice(0, 26), [])
    await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText('ran call 26')
    expect(textOfRows()).toHaveLength(25)
    expect(textOfRows()[0]?.[2]).toBe('ran call 26')
    serving.logs = withRows(many, [])
    await tick(FOLLOW_MS + 500)
    expect(await part(NAME).findByText('ran call 30')).toBeTruthy()
    expect(textOfRows()[0]?.[2]).toBe('ran call 30')
    expect(part(NAME).queryByText('ran call 1')).toBeNull()
  })

  it('does not read again while the tab is hidden, and reads at once when it is shown', async () => {
    serving.logs = withRows([READ])
    const page = await showing({ agents: serving.agents, answers: live })
    await part(NAME).findByText(READ.text)
    const before = timesAsked(page, LOGS)
    focusManager.setFocused(false)
    await tick(FOLLOW_MS * 4)
    expect(timesAsked(page, LOGS)).toBe(before)
    focusManager.setFocused(true)
    await tick(FOLLOW_MS)
    expect(timesAsked(page, LOGS)).toBeGreaterThan(before)
  })
})
