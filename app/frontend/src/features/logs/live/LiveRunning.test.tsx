import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Seen } from '../../../test/fakeServer'
import { aLive, aRunning } from '../../../test/live'
import { refusal } from '../../../test/refusal'
import { tick } from '../../../test/time'
import { findStrip, openLive, panelSays, RUNNING, strip, waitForLog } from './test/livePage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

const AGENTS = aRunning({
  process: 'p2', kind: 'agents', title: 'Run of the agents', by: 'Priya Nair', seconds: 41, step: null, sentence: 'The Chief is reading.',
})

describe('what runs now, over the lines of the live log', () => {
  it('has a row for each process that runs: its title, its step in words, the seconds and who started it', async () => {
    openLive({ live: aLive({ running: [aRunning(), AGENTS] }) })
    const rows = (await screen.findByRole('region', { name: RUNNING })).querySelectorAll('li')
    expect(rows).toHaveLength(2)
    const checks = within(rows[0] ?? document.body)
    expect(checks.getByText('Run the checks')).toBeTruthy()
    expect(checks.getByText('step 3 of 6: Check the clocks')).toBeTruthy()
    expect(checks.getByText('3 s')).toBeTruthy()
    expect(checks.getByText('Ana Ruiz')).toBeTruthy()
  })

  it('says the server\'s sentence for a process that has no step, and that no name was taken when none was', async () => {
    openLive({ live: aLive({ running: [{ ...AGENTS, by: null }] }) })
    await screen.findByRole('region', { name: RUNNING })
    expect(strip().getByText('The Chief is reading.')).toBeTruthy()
    expect(strip().getByText('no name taken')).toBeTruthy()
    expect(strip().queryByText(/^step /)).toBeNull()
  })

  it('is not there when nothing runs', async () => {
    openLive({ live: aLive({ running: [] }) })
    await waitForLog()
    expect(screen.queryByRole('region', { name: RUNNING })).toBeNull()
  })

  it('counts the seconds up between reads from the number the server gave, and takes the server\'s number when it has read again', async () => {
    let seconds = 3
    const slow = (seen: Seen) => ({ json: aLive({ running: [aRunning({ seconds })] }), delayMs: seen.url.includes('after') ? 2500 : undefined })
    openLive({ answers: { 'GET /api/live': slow } })
    await screen.findByText('3 s')
    seconds = 8
    await tick(1000)
    expect(screen.getByText('4 s')).toBeTruthy()
    await tick(1000)
    expect(screen.getByText('5 s')).toBeTruthy()
    await tick(1500)
    expect(screen.getByText('8 s')).toBeTruthy()
  })

  it('stops counting for a process the server no longer lists: its row is gone and it leaves no timer', async () => {
    let running = true
    const now = () => aLive({ running: running ? [aRunning()] : [] })
    openLive({ live: now })
    await screen.findByText('3 s')
    running = false
    await tick(1000)
    await waitFor(() => expect(screen.queryByRole('region', { name: RUNNING })).toBeNull())
    const timers = vi.getTimerCount()
    await tick(5000)
    expect(vi.getTimerCount()).toBe(timers)
    expect(screen.queryByText(/ s$/)).toBeNull()
  })
})

describe('Open and Stop, in the row of a process', () => {
  it('opens the process in the Processes panel, at that process', async () => {
    openLive({ live: aLive({ running: [aRunning({ process: 'p7', title: 'Score the run' })] }) })
    expect(panelSays()).toBe('closed')
    fireEvent.click(await (await findStrip()).findByRole('button', { name: 'Open Score the run' }))
    expect(panelSays()).toBe('p7')
  })

  it('has no Stop for a process the server says cannot be stopped', async () => {
    openLive({ live: aLive({ running: [aRunning({ can_stop: false })] }) })
    await screen.findByRole('region', { name: RUNNING })
    expect(strip().queryByRole('button', { name: /Stop/ })).toBeNull()
  })

  it('has Stop for a run of the agents that can be stopped, and it stops through the page\'s own stop: the dialog that asks the name', async () => {
    const page = openLive({ live: aLive({ running: [{ ...AGENTS, can_stop: true }] }), answers: { 'POST /api/agents/stop': { json: { ok: true } } } })
    fireEvent.click(await (await findStrip()).findByRole('button', { name: 'Stop' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Stop the agents' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Stop the agents' }))
    await waitFor(() => expect(page.server.sent('POST /api/agents/stop')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('has the same Stop for a recheck, which the same call ends', async () => {
    openLive({ live: aLive({ running: [{ ...AGENTS, kind: 'recheck', title: 'Recheck', can_stop: true }] }) })
    expect(await (await findStrip()).findByRole('button', { name: 'Stop' })).toBeTruthy()
  })

  it('has Stop for the scheduler too, which asks the name and stops the scheduler through the page\'s own stop of it', async () => {
    const answers = { 'POST /api/scheduler/stop': { json: { running: false } } }
    const scheduler = aRunning({ process: 'p3', kind: 'scheduler', title: 'The scheduler', can_stop: true, step: null })
    const page = openLive({ live: aLive({ running: [scheduler] }), answers })
    fireEvent.click(await (await findStrip()).findByRole('button', { name: 'Stop' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Stop the scheduler' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Stop the scheduler' }))
    await waitFor(() => expect(page.server.sent('POST /api/scheduler/stop')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('has no Stop for a process the page has no stop for, whatever the server says of it', async () => {
    openLive({ live: aLive({ running: [aRunning({ kind: 'checks', can_stop: true })] }) })
    await findStrip()
    expect(strip().queryByRole('button', { name: /Stop/ })).toBeNull()
  })

  it('says the server\'s sentence when it refuses the stop, as every other stop does', async () => {
    const answers = { 'POST /api/agents/stop': refusal(403, 'Only a saved person may stop the agents.') }
    openLive({ live: aLive({ running: [{ ...AGENTS, can_stop: true }] }), answers })
    fireEvent.click(await (await findStrip()).findByRole('button', { name: 'Stop' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Stop the agents' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Nobody Known' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Stop the agents' }))
    expect(await screen.findByText(/Only a saved person may stop the agents\./)).toBeTruthy()
  })
})
