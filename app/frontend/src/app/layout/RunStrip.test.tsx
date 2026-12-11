import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aControls } from '../../test/controls'
import { aLive, aRunning } from '../../test/live'
import { aMorning, aMorningWithNoRun } from '../../test/morning'
import { aScheduler } from '../../test/scheduler'
import { deskBar } from '../../test/bar'
import { LATE_MS, tick } from '../../test/time'
import { openBar, strip, wordsOf } from './test/barPage'

describe('the run strip: where the run stands, each time the server\'s', () => {
  it('says the run and its phase, the time the data is as of and when the checks ran, as GET /morning gives them', async () => {
    await openBar()
    await waitFor(() => expect(wordsOf(strip())).toContain('Run practice-20261201T213652Z'))
    expect(wordsOf(strip())).toContain('Phase auto')
    expect(wordsOf(strip())).toContain('Data as of 07:45')
    expect(wordsOf(strip())).toContain('Code checks done 21:36')
  })

  it('says that each market is judged at its own time when the run names no time', async () => {
    const morning = aMorning()
    await openBar({ 'GET /api/morning': { json: { ...morning, run: morning.run === null ? null : { ...morning.run, at: null } } } })
    await waitFor(() => expect(wordsOf(strip())).toContain('Data as of each market at its own time'))
  })

  it('says the state of the agents in words when their notes were not written', async () => {
    await openBar()
    await waitFor(() => expect(wordsOf(strip())).toContain('AI notes have not started'))
  })

  it('says when the agents\' notes were written', async () => {
    const ran = aMorning({ agent: { state: 'ran', reason: 'The agent finished and wrote its findings.', at: '2026-11-04T07:53:00Z' } })
    await openBar({ 'GET /api/morning': { json: ran } })
    await waitFor(() => expect(wordsOf(strip())).toContain('AI notes ready 07:53'))
  })

  it('says the agents have not started when the server gives a time for a state that is not ran, and no process of the agents runs', async () => {
    const starting = aMorning({ agent: { state: 'not_started', reason: 'The agent is starting.', at: '2026-11-04T11:23:00Z' } })
    await openBar({ 'GET /api/morning': { json: starting }, 'GET /api/live': { json: aLive() } })
    await waitFor(() => expect(wordsOf(strip())).toContain('AI notes have not started'))
    expect(wordsOf(strip())).not.toContain('ready 11:23')
  })

  it('says the agents are working, with the seconds the server counted, while a process of the agents runs', async () => {
    const live = aLive({ running: [aRunning({ kind: 'agents', seconds: 47 })] })
    await openBar({ 'GET /api/live': { json: live } })
    await waitFor(() => expect(wordsOf(strip())).toContain('AI notes working (47 s)'))
    expect(wordsOf(strip())).not.toContain('have not started')
  })

  it('says the scheduler\'s next job in the schedule\'s own time, and the model a run of the agents is pinned to', async () => {
    await openBar()
    await waitFor(() => expect(wordsOf(strip())).toContain('Next job pre-open, Thu 5 Nov 07:00 UTC'))
    await waitFor(() => expect(wordsOf(strip())).toContain('Model claude-opus-5-5'))
  })

  it('says that no job is due when the scheduler lists none', async () => {
    await openBar({ 'GET /api/scheduler': { json: aScheduler({ next: [] }) } })
    await waitFor(() => expect(wordsOf(strip())).toContain('Next job none due'))
  })

  it('says the next job is not recorded when the scheduler could not read its schedule, which is not that none is due', async () => {
    await openBar({ 'GET /api/scheduler': { json: aScheduler({ next: null, problem: 'config/schedule.json is not valid JSON.' }) } })
    await waitFor(() => expect(wordsOf(strip())).toContain('Next job not recorded'))
    expect(wordsOf(strip())).not.toContain('none due')
  })

  it('says that no model is named when the job card could not be read, and does not make one up', async () => {
    const problems = [{ part: 'run_limits', sentence: 'agent.json is not valid JSON.' }]
    await openBar({ 'GET /api/controls': { json: aControls({ run_limits: null, problems }) } })
    await waitFor(() => expect(wordsOf(strip())).toContain('Next job'))
    expect(wordsOf(strip())).not.toContain('Model')
  })

  it('says that no run is on record for a day with none', async () => {
    await openBar({ 'GET /api/morning': { json: aMorningWithNoRun() } })
    await waitFor(() => expect(wordsOf(strip())).toContain('No run for this day yet.'))
  })

  it('opens the steps of the run from the strip, and marks its button pressed while the panel is open', async () => {
    await openBar()
    const steps = within(strip()).getByRole('button', { name: 'Run steps' })
    expect(steps.getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(steps)
    await waitFor(() => expect(steps.getAttribute('aria-pressed')).toBe('true'))
    fireEvent.click(steps)
    await waitFor(() => expect(steps.getAttribute('aria-pressed')).toBe('false'))
  })

  it('opens the Terminal from the strip, marks it pressed while it is open, and hides it from the same button', async () => {
    await openBar()
    const terminal = within(strip()).getByRole('button', { name: /Terminal/ })
    expect(terminal.getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(terminal)
    await waitFor(() => expect(terminal.getAttribute('aria-pressed')).toBe('true'))
    fireEvent.click(terminal)
    await waitFor(() => expect(terminal.getAttribute('aria-pressed')).toBe('false'))
    fireEvent.click(terminal)
    await waitFor(() => expect(terminal.getAttribute('aria-pressed')).toBe('true'))
  })

  it('stands in the bar\'s banner, under the dark part, and leaves what a tool says to the card of its button', async () => {
    await openBar()
    const banner = deskBar()
    expect(banner.contains(strip())).toBe(true)
    expect(screen.queryByRole('status', { name: 'What the last tool said' })).toBeNull()
  })
})

describe('the run strip before the server has answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is reading the run until the server answers, and then says the run', async () => {
    await openBar({ 'GET /api/morning': { json: aMorning(), delayMs: LATE_MS } })
    expect(wordsOf(strip())).toContain('Reading the run.')
    expect(wordsOf(strip())).not.toContain('Run practice-20261201T213652Z')
    await tick(LATE_MS)
    await waitFor(() => expect(wordsOf(strip())).toContain('Run practice-20261201T213652Z'))
  })
})
