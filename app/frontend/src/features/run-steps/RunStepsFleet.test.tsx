import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { anAgents, anAgentsAtWork, teamWith } from '../../test/agents'
import { aWholePipeline, wholeSteps } from '../../test/runSteps'
import { aStep } from '../../test/runSteps'
import { anAgentsStarted } from '../tools/test/answers'
import { drawer, framed, gone, stepLine } from './test/panelPage'

// The Run steps panel names the fleet: step 7 the lead, step 8 the four helper subagents each with where it stands and the way to its node in the fleet on Run,
// step 12 the judge with its votes, and step 7 offers Run the agents when the evidence sheet is ready.
const open = async (answers: Parameters<typeof framed>[0] = {}) => {
  const page = framed({ 'GET /api/pipeline': { json: aWholePipeline() }, ...answers })
  fireEvent.click(screen.getByRole('button', { name: 'Run steps' }))
  await screen.findByRole('dialog', { name: 'Run steps' })
  await drawer().findByRole('button', { name: 'Lead agent' })
  return page
}
const agentsOf = (name: string) => within(stepLine(name)).getAllByRole('listitem').map((one) => one.textContent)

describe('Run steps: the fleet in the steps', () => {
  it('names the lead at step 7, with where it stands, its calls so far, and the way to its node in the fleet on Run', async () => {
    await open()
    await within(stepLine('Lead agent')).findByText('premarket-run')
    expect(agentsOf('Lead agent')).toEqual(['premarket-rundoneCalls 41'])
    expect(within(stepLine('Lead agent')).getByRole('link', { name: 'premarket-run' }).getAttribute('href')).toBe('#/run/agents/premarket-run')
  })

  it('names the four helper subagents at step 8, in the server\'s order, each with where it stands and its calls, each a link to its node', async () => {
    await open()
    await within(stepLine('Helpers investigate')).findByText('risk-changes')
    expect(agentsOf('Helpers investigate')).toEqual([
      'systems-connectivitydoneCalls 12', 'prices-positionsdoneCalls 9', 'risk-changesnot usedCalls 0', 'forecasts-alphasnot usedCalls 0',
    ])
    expect(within(stepLine('Helpers investigate')).getAllByRole('link').map((one) => one.getAttribute('href'))).toEqual([
      '#/run/agents/systems-connectivity', '#/run/agents/prices-positions', '#/run/agents/risk-changes', '#/run/agents/forecasts-alphas',
    ])
  })

  it('names the judge at step 12, with its votes for each draft as the server read them, and where it stands', async () => {
    await open()
    await within(stepLine('Judges')).findByText('judge')
    expect(agentsOf('Judges')).toEqual(['judgenot runVotes 3 votes a draft'])
    expect(within(stepLine('Judges')).getByRole('link', { name: 'judge' }).getAttribute('href')).toBe('#/run/agents/judge')
  })

  it('says not recorded for the votes of a judge whose settings the server could not read, and for a call count it did not give', async () => {
    const agents = anAgents({ agents: teamWith('judge', { judging: null }).map((one) => (one.name === 'risk-changes' ? { ...one, calls: null } : one)) })
    await open({ 'GET /api/agents': { json: agents } })
    await within(stepLine('Judges')).findByText('judge')
    expect(agentsOf('Judges')).toEqual(['judgenot runVotes not recorded'])
    expect(agentsOf('Helpers investigate')[2]).toBe('risk-changesnot usedCalls not recorded')
  })

  it('says that the agents could not be read, in the server\'s words, and offers nothing to start', async () => {
    await open({ 'GET /api/agents': { status: 409, json: { error: { code: 'unreadable', message: 'The briefs cannot be read.' } } } })
    expect(await drawer().findAllByText(/The agents could not be read: The briefs cannot be read\./)).toHaveLength(3)
    expect(within(stepLine('Lead agent')).queryByRole('button', { name: 'Run the agents' })).toBeNull()
  })
})

describe('Run steps: Run the agents at the lead\'s step', () => {
  const STARTED = { 'POST /api/agents': { json: anAgentsStarted() }, 'POST /api/agents/stop': { json: { ok: true } } }

  it('offers it when the evidence sheet is ready, beside the lead', async () => {
    await open()
    expect(await within(stepLine('Lead agent')).findByRole('button', { name: 'Run the agents' })).toBeTruthy()
    expect(within(stepLine('Helpers investigate')).queryByRole('button', { name: 'Run the agents' })).toBeNull()
  })

  it('offers nothing while the evidence sheet is not ready: the step that writes it has not finished', async () => {
    const steps = wholeSteps().map((step) => (step.key === 'findings' ? aStep({ ...step, status: 'active', summary: '' }) : step))
    await open({ 'GET /api/pipeline': { json: aWholePipeline({ steps }) } })
    await within(stepLine('Lead agent')).findByText('premarket-run')
    expect(within(stepLine('Lead agent')).queryByRole('button', { name: /Run the agents|Stop/ })).toBeNull()
  })

  it('closes the panel and opens the dialog the Run screen opens, and starts the agents under the name given: never a dialog inside the panel', async () => {
    const page = await open(STARTED)
    fireEvent.click(await within(stepLine('Lead agent')).findByRole('button', { name: 'Run the agents' }))
    await waitFor(() => expect(gone()).toBeNull())
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Start under your name' }))
    const sent = () => page.server.seen.filter((one) => one.method === 'POST' && one.url.endsWith('/api/agents')).map((one) => one.body)
    await waitFor(() => expect(sent()).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('shows the lead working, and the Stop the Run screen offers in the place of Start, while the agents work', async () => {
    await open({ ...STARTED, 'GET /api/agents': { json: anAgentsAtWork(7) } })
    await within(stepLine('Lead agent')).findByText('working')
    expect(agentsOf('Lead agent')).toEqual(['premarket-runworkingCalls 7'])
    expect(within(stepLine('Lead agent')).queryByRole('button', { name: 'Run the agents' })).toBeNull()
    fireEvent.click(within(stepLine('Lead agent')).getByRole('button', { name: 'Stop' }))
    await waitFor(() => expect(gone()).toBeNull())
    expect(await screen.findByRole('dialog', { name: 'Stop the agents' })).toBeTruthy()
  })

  it('keeps Run the agents, and offers no Stop, for a recheck: Stop stops the run of the agents, and the server says nothing runs for a recheck', async () => {
    const run = { mode: 'recheck' as const, started_at: '2026-12-01T21:40:00Z', finished_at: null, outcome: null }
    await open({ ...STARTED, 'GET /api/agents': { json: { ...anAgentsAtWork(2), run } } })
    await within(stepLine('Lead agent')).findByText('working')
    expect(within(stepLine('Lead agent')).getByRole('button', { name: 'Run the agents' })).toBeTruthy()
    expect(within(stepLine('Lead agent')).queryByRole('button', { name: 'Stop' })).toBeNull()
  })
})
