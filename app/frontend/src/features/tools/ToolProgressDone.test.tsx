import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../api/polling'
import { aProcess, aProcessDetail, aProcessList, checksSteps } from '../../test/processes'
import { LATE_MS, tick } from '../../test/time'
import { block, finished, running, serving, startChecks } from './test/progressPage'

describe('the block of a tool that ends: one line when it is done, its steps behind a button, and in view while they matter', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.list = aProcessList()
    serving.detail = aProcessDetail()
  })
  afterEach(() => vi.useRealTimers())

  it('says a run that is done in one line, the server\'s sentence and the run id, and keeps its steps behind a plain button', async () => {
    await startChecks()
    serving.list = aProcessList([finished])
    serving.detail = aProcessDetail(finished)
    await tick(LATE_MS)
    const done = within(await screen.findByRole('status', { name: 'What the last tool said' }))
    const line = await done.findByText('The checks ran, steps 1 to 6.')
    expect(line.textContent).toBe('The checks ran, steps 1 to 6. Run practice-20261104T075000Z')
    expect(done.queryByText('The checks ran. Run practice-20261104T075000Z.')).toBeNull()
    expect(done.queryAllByRole('listitem')).toHaveLength(0)
    expect(done.queryByText('Read the data')).toBeNull()
    expect(done.getAllByText('Done')).toHaveLength(1)
    expect(done.getByRole('button', { name: 'Show the steps' }).hasAttribute('aria-expanded')).toBe(false)
  })

  it('shows the steps when Show the steps is pressed, with what each found, and hides them again by the next press', async () => {
    await startChecks()
    serving.list = aProcessList([finished])
    serving.detail = aProcessDetail(finished)
    await tick(LATE_MS)
    const done = within(await screen.findByRole('status', { name: 'What the last tool said' }))
    fireEvent.click(await done.findByRole('button', { name: 'Show the steps' }))
    expect(done.getAllByRole('listitem')).toHaveLength(6)
    expect(done.getAllByText('Done')).toHaveLength(7)
    expect(done.queryByRole('button', { name: 'Show the steps' })).toBeNull()
    fireEvent.click(done.getByRole('button', { name: 'Hide the steps' }))
    expect(done.queryAllByRole('listitem')).toHaveLength(0)
    expect(done.getByRole('button', { name: 'Show the steps' })).toBeTruthy()
  })

  it('keeps the steps in view while it runs and when it failed, where a person looks for the step that stopped it: no button for them', async () => {
    await startChecks()
    serving.list = aProcessList([running(2, 3)])
    serving.detail = aProcessDetail(running(2, 3))
    await tick(PROCESS_FOLLOW_MS)
    expect(await within(block()).findAllByRole('listitem')).toHaveLength(6)
    expect(within(block()).queryByRole('button', { name: 'Show the steps' })).toBeNull()
    const stopped = aProcess({ id: 'p9', state: 'failed', sentence: 'It failed: step 3 stopped it.', steps: checksSteps(2) })
    serving.list = aProcessList([stopped])
    serving.detail = aProcessDetail(stopped)
    await tick(LATE_MS)
    expect(await within(block()).findByText('It failed: step 3 stopped it.')).toBeTruthy()
    expect(within(block()).getAllByRole('listitem')).toHaveLength(6)
    expect(within(block()).queryByRole('button', { name: 'Show the steps' })).toBeNull()
  })
})
