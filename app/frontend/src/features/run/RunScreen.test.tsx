import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aRunPipeline, PHASES } from '../../test/runSteps'
import { cellsOf } from '../../test/parts'
import { main, part, rowsOf } from '../../test/screen'
import { showing, WHERE } from './test/runPage'

/** The cards of Run, top to bottom: the fleet, the team with what the agents are doing now under it, the controls, the scheduler, the steps, the runs. */
const CARDS = ['The fleet', 'The team', 'Run', 'Scheduler', 'The steps', 'Runs of the agents']
const LOGS = 'GET /api/logs?order=newest'

describe('the Run screen: the fleet, the controls, the scheduler, the steps and the runs', () => {
  it('is the screen of the Run tab, titled Run, and starts with the server\'s sentence', async () => {
    await showing()
    expect(screen.getByRole('heading', { level: 1, name: 'Run' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Run' }).getAttribute('aria-current')).toBe('page')
    expect(main().getByText(WHERE)).toBeTruthy()
  })

  it('has six cards in the middle, the fleet first; the earlier runs and what the agents do now are not cards of their own', async () => {
    await showing()
    await part('The team').findByRole('table', { name: 'The agents' })
    const regions = main().getAllByRole('region')
    expect(regions.filter((card) => card.classList.contains('dx-part')).map((card) => card.querySelector('h2')?.textContent)).toEqual(CARDS)
    expect(regions.map((card) => card.querySelector('h2, h3')?.textContent)).toEqual([
      'The fleet', 'The team', 'What the agents are doing now', 'Run', 'Scheduler', 'The steps', 'Runs of the agents',
    ])
    expect(part('The team').getByRole('region', { name: 'What the agents are doing now' })).toBeTruthy()
  })

  it('draws the agents table and what the agents are doing now once, on Run, and the Agents screen nowhere', async () => {
    await showing()
    await part('The team').findByRole('table', { name: 'The agents' })
    expect(main().getAllByRole('table', { name: 'The agents' })).toHaveLength(1)
    expect(main().getAllByRole('region', { name: 'What the agents are doing now' })).toHaveLength(1)
    expect(screen.queryByRole('link', { name: 'Agents' })).toBeNull()
    expect(main().queryByRole('link', { name: /Open the agents/ })).toBeNull()
  })

  it('reads the pipeline, the team and the log of the day once each, the log newest first, and asks for no day when the address names none', async () => {
    const page = await showing()
    await part('Runs of the agents').findByRole('table')
    const asked = page.server.asked()
    for (const read of ['GET /api/pipeline', 'GET /api/agents', LOGS]) expect(asked.filter((one) => one === read)).toEqual([read])
    expect(asked).not.toContain('GET /api/logs')
  })

  it('reads the day the address names', async () => {
    const page = await showing({ search: '?day=best_case' })
    await part('Runs of the agents').findByRole('table')
    expect(page.server.asked().filter((one) => /\/api\/(pipeline|agents|logs)/.test(one)).sort()).toEqual([
      'GET /api/agents?day=best_case', 'GET /api/logs?day=best_case&order=newest', 'GET /api/pipeline?day=best_case',
    ])
  })

  it('says what could not be read of the run, in the server\'s words, when the pipeline is refused, and draws no part of the run', async () => {
    await showing({
      wait: false,
      answers: { 'GET /api/pipeline': { status: 404, json: { error: { code: 'not_found', message: 'There is no run for this day.' } } } },
    })
    expect(await screen.findByText('There is no run for this day.')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'The run did not load' })).toBeTruthy()
    expect(main().queryByRole('region', { name: 'The steps' })).toBeNull()
    expect(main().queryByRole('region', { name: 'The fleet' })).toBeNull()
  })
})

describe('Run: the steps of workflow.json in their phases', () => {
  it('draws every step the server listed in its phase, with who does it and where it stands in words', async () => {
    await showing()
    const steps = part('The steps')
    expect(steps.getAllByRole('columnheader').map((head) => head.textContent)).toEqual(expect.arrayContaining(PHASES.map((block) => block.name)))
    const approval = steps.getByRole('row', { name: /Approve the words/ })
    expect(within(approval).getByRole('cell', { name: 'Person' })).toBeTruthy()
    expect(within(approval).getByText('Waiting for a person')).toBeTruthy()
    expect(rowsOf(steps).filter((row) => within(row).queryByRole('link') !== null)).toHaveLength(6)
  })

  it('says the server\'s one line of the steps first, and each step\'s sentence of what it found', async () => {
    await showing()
    const steps = part('The steps')
    expect(steps.getByText('Six steps for the checks, five for the agents, then the desk decides.')).toBeTruthy()
    const lead = steps.getByRole('row', { name: /Lead agent/ })
    expect(cellsOf(lead).at(-1)).toBe('The agent wrote findings.json.')
  })

  it('names the mark of a step by its number and its word, and not by colour', async () => {
    await showing()
    const row = part('The steps').getByRole('row', { name: /Lead agent/ })
    expect(within(row).getByText('AI', { selector: '.sr-only, span' })).toBeTruthy()
    expect(within(row).getByRole('cell', { name: /7/ })).toBeTruthy()
  })

  it('shows the phase of the steps no phase names, and no step is left out', async () => {
    await showing({ pipeline: aRunPipeline({ blocks: PHASES.slice(0, 2) }) })
    expect(part('The steps').getByRole('columnheader', { name: 'Other steps' })).toBeTruthy()
    expect(part('The steps').getByRole('link', { name: 'Approve the words' })).toBeTruthy()
  })
})

describe('Run: a step\'s output opens in a dialog, and the address names the step', () => {
  it('opens from the name of a step, and the address becomes the step\'s', async () => {
    await showing()
    fireEvent.click(part('The steps').getByRole('link', { name: 'Start' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Step 1: Start' }))
    expect(dialog.getByText('The scheduler starts the run before each open, or a named person does.')).toBeTruthy()
    expect(window.location.hash).toBe('#/run/trigger')
  })

  it('opens at once when the page is opened at the step\'s address, and goes back to #/run when it is closed', async () => {
    await showing({ hash: '/run/trigger' })
    const dialog = await screen.findByRole('dialog', { name: 'Step 1: Start' })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.hash).toBe('#/run')
  })

  it('opens no dialog for an address that names a step the server did not list', async () => {
    await showing({ hash: '/run/nothing-like-it' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(part('The steps')).toBeTruthy()
  })
})
