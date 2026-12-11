import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../api/polling'
import { aProcess, aProcessDetail, aProcessList, aRunningProcess, checksSteps } from '../../test/processes'
import { LATE_MS, tick } from '../../test/time'
import { block, card, finished, running, serving, startChecks } from './test/progressPage'
import { CHECKS, open, openDialog, typeName } from './test/toolsPage'

describe('a tool that works: its button, and the block in its card', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.list = aProcessList()
    serving.detail = aProcessDetail()
  })
  afterEach(() => vi.useRealTimers())

  it('says on its button what it is doing, with the spinner, and turns the button off while it works', async () => {
    await startChecks()
    const button = await card().findByRole('button', { name: 'Running the checks…' })
    expect(button.getAttribute('aria-disabled')).toBe('true')
    expect(button.getAttribute('data-busy')).toBe('true')
    expect(card().queryByRole('button', { name: CHECKS })).toBeNull()
  })

  it('follows the process the server lists for it, every second: its sentence, its steps ticking with what each found, and the seconds', async () => {
    await startChecks()
    serving.list = aProcessList([running(2, 3)])
    serving.detail = aProcessDetail(running(2, 3))
    await tick(PROCESS_FOLLOW_MS)
    expect(await within(block()).findByText('Step 3 of 6 is running: Read the data.')).toBeTruthy()
    expect(within(block()).getByText('3 s')).toBeTruthy()
    expect(within(block()).getAllByRole('listitem').map((step) => step.textContent)).toEqual([
      '1Read the data DoneRead the data: 1 of 6 read.',
      '2Read the context DoneRead the context: 2 of 6 read.',
      '3Check the clocks Running',
      '4Check the evidence Waiting',
      '5Compare the sources Waiting',
      '6Write the record Waiting',
    ])
    serving.detail = aProcessDetail(running(4, 5))
    await tick(PROCESS_FOLLOW_MS)
    expect(within(block()).getByText('5 s')).toBeTruthy()
    expect(within(block()).getAllByText('Done')).toHaveLength(4)
  })

  it('does not take a process that was already running for the one it started', async () => {
    serving.list = aProcessList([aRunningProcess({ id: 'p8', sentence: 'Step 1 of 6 is running: someone else\'s.' })])
    await startChecks()
    await tick(PROCESS_FOLLOW_MS * 2)
    expect(within(block()).queryByText(/someone else/)).toBeNull()
    expect(within(block()).getByText('Running the checks.')).toBeTruthy()
  })

  it('becomes the result when it ends: done in words, the way to what it made, its steps kept out of the way, and no dump of text', async () => {
    await startChecks()
    serving.list = aProcessList([running(2, 3)])
    serving.detail = aProcessDetail(running(2, 3))
    await tick(PROCESS_FOLLOW_MS)
    serving.list = aProcessList([finished])
    serving.detail = aProcessDetail(finished)
    await tick(LATE_MS)
    const done = within(await screen.findByRole('status', { name: 'What the last tool said' }))
    expect(await done.findByText('The checks ran, steps 1 to 6.')).toBeTruthy()
    expect(done.getAllByText('Done')).toHaveLength(1)
    expect(done.getByText('6 s')).toBeTruthy()
    expect(done.queryAllByRole('listitem')).toHaveLength(0)
    expect(done.getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Open Today', '#/today'], ['Open the Logs', '#/logs'],
    ])
    expect(done.queryByRole('link', { name: 'Open Sources' })).toBeNull()
    expect(block().querySelector('pre')).toBeNull()
  })

  it('says it failed in words, with the server\'s sentence, when the process failed', async () => {
    await startChecks()
    const failed = aProcess({ id: 'p9', state: 'failed', sentence: 'It failed: it ended with exit code 2.', steps: checksSteps(2) })
    serving.list = aProcessList([failed])
    serving.detail = aProcessDetail(failed)
    await tick(LATE_MS)
    const result = within(await screen.findByRole('status', { name: 'What the last tool said' }))
    expect(await result.findByText('It failed: it ended with exit code 2.')).toBeTruthy()
    expect(result.getByText('Failed')).toBeTruthy()
  })

  it('opens the process in the panel on the right, with everything it printed, from a button of the block', async () => {
    await startChecks()
    serving.list = aProcessList([finished])
    serving.detail = aProcessDetail({ ...finished, output: 'Step 1: read.\n' })
    await tick(LATE_MS)
    fireEvent.click(await within(block()).findByRole('button', { name: 'See what it printed' }))
    const panel = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect((await panel.findByRole('region', { name: 'What it printed' })).textContent).toBe('Step 1: read.\n')
  })

  it('stays until it is dismissed, and then takes the process away with it', async () => {
    await startChecks()
    serving.list = aProcessList([finished])
    serving.detail = aProcessDetail(finished)
    await tick(LATE_MS)
    await within(block()).findByText('The checks ran, steps 1 to 6.')
    await tick(PROCESS_FOLLOW_MS * 3)
    expect(within(block()).getByText('The checks ran, steps 1 to 6.')).toBeTruthy()
    fireEvent.click(within(block()).getByRole('button', { name: 'Dismiss' }))
    await waitFor(() => expect(card().queryByRole('status', { name: 'What the last tool said' })).toBeNull())
  })
})

describe('a tool that does not work, in its card', () => {
  it('says the refusal in the server\'s sentence, and nothing of a process', async () => {
    open({ 'POST /api/checks': { status: 403, json: { error: { code: 'person_not_saved', message: 'Dana Fox is not a saved person.' } } } })
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    const status = within(await screen.findByRole('status', { name: 'What the last tool said' }))
    expect(await status.findByText('Refused: Dana Fox is not a saved person.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'See what it printed' })).toBeNull()
  })
})
