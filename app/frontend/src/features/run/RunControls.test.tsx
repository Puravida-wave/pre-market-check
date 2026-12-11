import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aRecheckStarted } from '../tools/test/answers'
import { aRunPipeline, atWork } from '../../test/runSteps'
import { refusal } from '../../test/refusal'
import { LATE_MS } from '../../test/time'
import { part } from '../../test/screen'
import { showing } from './test/runPage'
import { button, pressThrough, sentTo, TOOLS } from './test/toolsPage'

describe('Run: the controls of the run', () => {
  it('has Run the checks as the one main button, with Run the agents and Recheck beside it', async () => {
    await showing({ answers: TOOLS })
    expect(button('Run', 'Run the checks').className).toContain('btn-primary')
    expect(button('Run', 'Run the agents').className).not.toContain('btn-primary')
    expect(part('Run').getAllByRole('button').map((one) => one.textContent)).toEqual(['Run the checks', 'Run the agents', 'Recheck'])
  })

  it('puts Stop in the place of Run the agents while a step is at work, and turns Recheck off with the reason', async () => {
    await showing({ pipeline: atWork(), answers: TOOLS })
    expect(button('Run', 'Stop')).toBeTruthy()
    expect(part('Run').queryByRole('button', { name: 'Run the agents' })).toBeNull()
    const recheck = button('Run', 'Recheck')
    expect(recheck.getAttribute('aria-disabled')).toBe('true')
    expect(recheck.getAttribute('title')).toBe('The agents are working.')
  })

  it('sends the time to judge the day at, in the sandbox, under the name given, and names no day when the address names none', async () => {
    const page = await showing({ answers: TOOLS })
    fireEvent.click(button('Run', 'Run the checks'))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the checks' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.change(await dialog.findByLabelText('Judge the day at (optional)'), { target: { value: '07:30' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Run the checks' }))
    await waitFor(() => expect(sentTo(page, '/api/checks')).toEqual([{ by: 'Ana Ruiz', at: '07:30' }]))
  })

  it('says what a run of the agents is allowed (model, turns, minutes, cost) before it starts, and that the cost is an estimate', async () => {
    await showing({ answers: TOOLS })
    fireEvent.click(button('Run', 'Run the agents'))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
    expect(await dialog.findByText('A run is allowed 100 turns, 30 minutes and $10.00. Model: claude-opus-5-5.')).toBeTruthy()
    expect(dialog.getByText("The cost is Claude Code's estimate, not a bill.")).toBeTruthy()
  })

  it('starts the agents under the name given, from the dialog\'s own button, and sends nothing before it', async () => {
    const page = await showing({ answers: TOOLS })
    fireEvent.click(button('Run', 'Run the agents'))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
    expect(sentTo(page, '/api/agents')).toEqual([])
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Start under your name' }))
    await waitFor(() => expect(sentTo(page, '/api/agents')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('says that what a run is allowed could not be read, in the server\'s sentence, and still lets the agents be started', async () => {
    const sentence = 'The job card cannot be read.'
    await showing({
      answers: { ...TOOLS, 'GET /api/controls': { json: { limits: null, run_limits: null, spend: null, problems: [{ part: 'run_limits', sentence }] } } },
    })
    fireEvent.click(button('Run', 'Run the agents'))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
    expect(await dialog.findByText(sentence)).toBeTruthy()
    expect(dialog.getByRole('button', { name: 'Start under your name' })).toBeTruthy()
  })

  it('rechecks under the name given', async () => {
    const page = await showing({ answers: TOOLS })
    await pressThrough('Run', 'Recheck', 'Recheck', 'Recheck')
    await waitFor(() => expect(sentTo(page, '/api/recheck')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('stops the agents under the name given, while they work', async () => {
    const page = await showing({ pipeline: atWork(), answers: TOOLS })
    await pressThrough('Run', 'Stop', 'Stop the agents', 'Stop the agents')
    await waitFor(() => expect(sentTo(page, '/api/agents/stop')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('names the day the address names in what it sends, and asks nothing of the server before the dialog\'s button', async () => {
    const page = await showing({ search: '?day=best_case', answers: TOOLS })
    await pressThrough('Run', 'Recheck', 'Recheck', 'Recheck')
    await waitFor(() => expect(sentTo(page, '/api/recheck')).toEqual([{ day: 'best_case', by: 'Ana Ruiz' }]))
  })

  it('says a refusal word for word and keeps the page as it was', async () => {
    await showing({ answers: { ...TOOLS, 'POST /api/recheck': refusal(403, 'Ana Ruiz is not a saved person.') } })
    await pressThrough('Run', 'Recheck', 'Recheck', 'Recheck')
    expect(await screen.findByText('Refused: Ana Ruiz is not a saved person.')).toBeTruthy()
    expect(button('Run', 'Recheck').getAttribute('aria-disabled')).toBeNull()
  })

  it('has no button on the card other than these three, and one main one', async () => {
    await showing({ pipeline: aRunPipeline(), answers: TOOLS })
    expect(part('Run').getAllByRole('button')).toHaveLength(3)
    expect(part('Run').getAllByRole('button').filter((one) => one.className.includes('btn-primary'))).toHaveLength(1)
  })
})

describe('Run: the controls while a tool works', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('turns every tool off while one works, and says why', async () => {
    await showing({ answers: { ...TOOLS, 'POST /api/recheck': { json: aRecheckStarted(), delayMs: LATE_MS } } })
    await pressThrough('Run', 'Recheck', 'Recheck', 'Recheck')
    await waitFor(() => expect(button('Run', 'Run the agents').getAttribute('aria-disabled')).toBe('true'))
    expect(button('Run', 'Run the agents').getAttribute('title')).toBe('A tool is working: one runs at a time.')
    expect(button('Scheduler', 'Start').getAttribute('aria-disabled')).toBe('true')
  })
})
