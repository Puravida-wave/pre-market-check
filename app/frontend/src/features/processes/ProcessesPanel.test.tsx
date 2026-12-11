import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { strip } from '../../app/layout/test/barPage'
import { aProcess, aRunningProcess, checksSteps } from '../../test/processes'
import { openPanel, openWith, stripButton } from './test/processesPage'

const CHECKS = aProcess({ id: 'p3', title: 'Run the checks', by: 'Ana Ruiz', seconds: 4, steps: checksSteps(6).map((step) => ({ ...step, state: 'done' })) })
const AGENTS = aRunningProcess({
  id: 'p2', kind: 'agents', title: 'Run of the agents', by: 'Tom Baker', seconds: 95, sentence: 'The agents are working on practice.',
})
const RESET = aProcess({
  id: 'p1', kind: 'reset', title: 'Make the sandbox again', day: null, by: null, state: 'failed', sentence: 'It failed: it ended with exit code 2.',
})

describe('the Processes button in the run strip', () => {
  it('stands beside Run steps and Terminal, and says nothing of a count when nothing runs', async () => {
    await openWith({ list: [CHECKS] })
    const names = within(strip()).getAllByRole('button').map((button) => button.textContent)
    expect(names).toEqual(expect.arrayContaining(['Run steps', 'Processes', '>_ Terminal']))
    expect(names.indexOf('Processes')).toBe(names.indexOf('Run steps') + 1)
    await waitFor(() => expect(stripButton().getAttribute('aria-pressed')).toBe('false'))
    expect(stripButton().textContent).toBe('Processes')
  })

  it('says how many processes run now, in its name and in its face', async () => {
    await openWith({ list: [AGENTS, aRunningProcess({ id: 'p4', kind: 'scheduler', title: 'Scheduler' }), CHECKS] })
    await waitFor(() => expect(stripButton().textContent).toBe('Processes 2'))
    expect(within(strip()).getByRole('button', { name: 'Processes 2 running' })).toBeTruthy()
  })
})

describe('the Processes panel', () => {
  it('opens from the right over the screen, with no menu and no dropdown, and marks its button pressed', async () => {
    await openWith({ list: [CHECKS] })
    const open = await openPanel()
    expect(open.getByRole('heading', { name: 'Processes' })).toBeTruthy()
    expect(screen.queryByRole('menu')).toBeNull()
    expect(screen.queryByRole('combobox')).toBeNull()
    expect(screen.getByRole('dialog', { name: 'Processes' }).classList.contains('side')).toBe(true)
  })

  it('lists the processes as the server gave them, newest first: title, who, when it started, seconds, state and sentence', async () => {
    await openWith({ list: [AGENTS, CHECKS, RESET] })
    const open = await openPanel()
    const items = await open.findAllByRole('listitem')
    expect(items.map((item) => item.textContent)).toEqual([
      'Run of the agentsRunningTom Baker · started 2026-11-04 07:50:00Z · 95 sThe agents are working on practice.',
      'Run the checksDoneAna Ruiz · started 2026-11-04 07:50:00Z · 4 sThe checks ran, steps 1 to 6.',
      'Make the sandbox againFailedno name taken · started 2026-11-04 07:50:00Z · 4 sIt failed: it ended with exit code 2.',
    ])
  })

  it('says the state of each process in a word, not by colour alone', async () => {
    await openWith({ list: [AGENTS, CHECKS, RESET, aProcess({ id: 'p0', state: 'stopped', sentence: 'Ana Ruiz stopped it.' })] })
    const open = await openPanel()
    const states = (await open.findAllByRole('listitem')).map((item) => item.querySelector('[data-state]')?.textContent)
    expect(states).toEqual(['Running', 'Done', 'Failed', 'Stopped'])
  })

  it('says in plain words that nothing was started when the server lists none', async () => {
    await openWith({ list: [] })
    const open = await openPanel()
    expect(await open.findByText('The App has not started anything yet.')).toBeTruthy()
    expect(open.queryByRole('list')).toBeNull()
  })

  it('says that the list could not be read, in the server\'s sentence, and does not say that nothing was started', async () => {
    await openWith({ list: [] }, { 'GET /api/processes': { status: 500, json: { error: { code: 'server_error', message: 'The list is not readable.' } } } })
    const open = await openPanel()
    expect(await open.findByText(/The processes could not be read: The list is not readable\./)).toBeTruthy()
    expect(open.queryByText('The App has not started anything yet.')).toBeNull()
  })

  it('gives the keyboard back to the strip\'s button when it is closed with Escape', async () => {
    await openWith({ list: [CHECKS] })
    stripButton().focus()
    await openPanel()
    fireEvent(screen.getByRole('dialog', { name: 'Processes' }), new Event('cancel', { cancelable: true }))
    expect(document.activeElement).toBe(stripButton())
  })
})
