import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../api/polling'
import { aProcess, aProcessDetail, aRunningProcess, checksSteps } from '../../test/processes'
import { tick } from '../../test/time'
import { openPanel, openWith } from './test/processesPage'

const CHECKS = aProcess({ id: 'p3', title: 'Run the checks', by: 'Ana Ruiz', seconds: 4, steps: checksSteps(6).map((step) => ({ ...step, state: 'done' })) })
const AGENTS = aRunningProcess({
  id: 'p2', kind: 'agents', title: 'Run of the agents', by: 'Tom Baker', seconds: 95, sentence: 'The agents are working on practice.',
})

describe('one process in the panel', () => {
  const detail = aProcessDetail({ ...CHECKS, output: 'Step 1: read.\nStep 2: read.\n' })

  it('opens when its item is pressed, in the same panel: what the list says of it, its steps with what each found, its output', async () => {
    await openWith({ list: [AGENTS, CHECKS], details: [detail] })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run the checks/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect(await one.findByText('The checks ran, steps 1 to 6.')).toBeTruthy()
    expect(one.getByText('Ana Ruiz')).toBeTruthy()
    expect(one.getByText('4 s')).toBeTruthy()
    expect(one.getAllByRole('listitem').map((step) => step.textContent)).toContain('1Read the data DoneRead the data: 1 of 6 read.')
    const output = one.getByRole('region', { name: 'What it printed' })
    expect(output.textContent).toBe('Step 1: read.\nStep 2: read.\n')
    expect(output.tagName).toBe('PRE')
  })

  it('goes back to the list from its button, and puts the keyboard on the item it came from', async () => {
    await openWith({ list: [AGENTS, CHECKS], details: [detail] })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run the checks/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    fireEvent.click(one.getByRole('button', { name: 'Back to the processes' }))
    const list = within(await screen.findByRole('dialog', { name: 'Processes' }))
    await waitFor(() => expect(document.activeElement).toBe(list.getByRole('button', { name: /Run the checks/ })))
  })

  it('says that only the end of what it printed is kept, when the server says it printed more', async () => {
    await openWith({ list: [CHECKS], details: [{ ...detail, truncated: true }] })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run the checks/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect(await one.findByText('This is the end of what it printed: the server kept only that.')).toBeTruthy()
  })

  it('says that nothing was printed, rather than leave the output blank', async () => {
    await openWith({ list: [CHECKS], details: [{ ...detail, output: '' }] })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run the checks/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect(await one.findByText('It has printed nothing.')).toBeTruthy()
  })

  it('says, in the server\'s sentence, that it could not be read, with a way back', async () => {
    const gone = { 'GET /api/processes/p3': { status: 404, json: { error: { code: 'not_found', message: 'The App no longer keeps process p3.' } } } }
    await openWith({ list: [CHECKS] }, gone)
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run the checks/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    expect(await one.findByText(/This process could not be read: The App no longer keeps process p3\./)).toBeTruthy()
    expect(one.getByRole('button', { name: 'Back to the processes' })).toBeTruthy()
  })
})

describe('a process that runs, in the panel', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('is read every second, shows what it printed since, and says when it has ended', async () => {
    let answer = aProcessDetail({ ...AGENTS, output: 'Chief: started.\n' })
    await openWith({ list: [AGENTS] }, { 'GET /api/processes/p2': () => ({ json: answer }) })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run of the agents/ }))
    const one = within(await screen.findByRole('dialog', { name: 'Run of the agents' }))
    expect((await one.findByRole('region', { name: 'What it printed' })).textContent).toBe('Chief: started.\n')
    const ended = aProcess({ id: 'p2', kind: 'agents', title: 'Run of the agents', sentence: 'It ended with exit code 0.' })
    answer = aProcessDetail({ ...ended, output: 'Chief: started.\nChief: done.\n' })
    await tick(PROCESS_FOLLOW_MS)
    expect(one.getByRole('region', { name: 'What it printed' }).textContent).toBe('Chief: started.\nChief: done.\n')
    expect(one.getByText('It ended with exit code 0.')).toBeTruthy()
  })

  it('keeps the newest line in view while it runs, and leaves the page where the person scrolled to', async () => {
    let foot: (inView: boolean) => void = () => undefined
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
        foot = (inView) => callback([{ isIntersecting: inView }])
      }

      observe = () => undefined
      disconnect = () => undefined
    })
    const heights = vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockReturnValue(900)
    let answer = aProcessDetail({ ...AGENTS, output: 'Chief: started.\n' })
    await openWith({ list: [AGENTS] }, { 'GET /api/processes/p2': () => ({ json: answer }) })
    const open = await openPanel()
    fireEvent.click(open.getByRole('button', { name: /Run of the agents/ }))
    const output = await within(await screen.findByRole('dialog', { name: 'Run of the agents' })).findByRole('region', { name: 'What it printed' })
    expect(output.scrollTop).toBe(900)
    heights.mockReturnValue(1200)
    answer = aProcessDetail({ ...AGENTS, output: 'Chief: started.\nChief: reading.\n' })
    await tick(PROCESS_FOLLOW_MS)
    expect(output.scrollTop).toBe(1200)
    act(() => foot(false))
    output.scrollTop = 10
    heights.mockReturnValue(1500)
    answer = aProcessDetail({ ...AGENTS, output: 'Chief: started.\nChief: reading.\nChief: writing.\n' })
    await tick(PROCESS_FOLLOW_MS)
    expect(output.textContent).toBe('Chief: started.\nChief: reading.\nChief: writing.\n')
    expect(output.scrollTop).toBe(10)
    act(() => foot(true))
    answer = aProcessDetail({ ...AGENTS, output: 'Chief: started.\nChief: reading.\nChief: writing.\nChief: done.\n' })
    await tick(PROCESS_FOLLOW_MS)
    expect(output.scrollTop).toBe(1500)
    heights.mockRestore()
    vi.unstubAllGlobals()
  })
})
