import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aRunPipeline, aStep, PHASES, someSteps } from '../../test/runSteps'
import { LATE_MS, tick } from '../../test/time'
import { drawer, framed, gone, stepLine } from './test/panelPage'

const strip = () => screen.getByRole('button', { name: 'Run steps' })
const open = async (answers: Parameters<typeof framed>[0] = {}) => {
  const page = framed(answers)
  fireEvent.click(strip())
  await screen.findByRole('dialog', { name: 'Run steps' })
  return page
}
/** The panel is closed with its own cancel, as Escape closes a dialog. */
const pressEscape = () => fireEvent(screen.getByRole('dialog', { name: 'Run steps' }), new Event('cancel', { cancelable: true }))

describe('Run steps: the steps of the run, from the right', () => {
  it('opens from Run steps in the run strip, titled Run steps, and the button says it is pressed while it is open', async () => {
    framed()
    expect(strip().getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(strip())
    expect((await screen.findByRole('heading', { level: 2, name: 'Run steps' })).closest('dialog')).toBeTruthy()
    expect(strip().getAttribute('aria-pressed')).toBe('true')
  })

  it('says where the run stands in the server\'s sentence, and what the steps are in its line, as the server wrote them', async () => {
    await open()
    const pipeline = aRunPipeline()
    expect(await drawer().findByText(`${pipeline.where} ${pipeline.one_line}`)).toBeTruthy()
  })

  it('lists every step in the phase the server put it in, in the order the server gave, each phase with its number above its name', async () => {
    await open()
    await drawer().findByRole('button', { name: 'Approve the words' })
    const phases = drawer().getAllByRole('region')
    expect(phases.map((phase) => phase.getAttribute('aria-label'))).toEqual(PHASES.map((block) => block.name))
    const third = within(drawer().getByRole('region', { name: 'People decide, code remembers' }))
    expect(third.getAllByRole('button').map((one) => one.textContent)).toEqual(['Approve the words', 'Recheck'])
    expect(third.getByText('Phase 3')).toBeTruthy()
    expect(third.getByRole('heading', { level: 3, name: 'People decide, code remembers' })).toBeTruthy()
  })

  it('draws as many phases and steps as the server lists, not a number of its own, each phase with the number the server gave it', async () => {
    const blocks = [{ id: 1, name: 'Code computes', steps: [1, 2], message: 'One.' }, { id: 7, name: 'The rest', steps: [7], message: 'Two.' }]
    await open({ 'GET /api/pipeline': { json: aRunPipeline({ steps: someSteps().slice(0, 3), blocks }) } })
    await drawer().findByRole('button', { name: 'Start' })
    const phases = drawer().getAllByRole('region')
    expect(phases).toHaveLength(2)
    expect(phases.flatMap((phase) => within(phase).getAllByRole('button'))).toHaveLength(3)
    expect(within(phases[1] ?? document.body).getByText('Phase 7')).toBeTruthy()
  })

  it('says who does a step, its own sentence, and where it stands in words with what the server found, and no time the server did not give', async () => {
    await open()
    await drawer().findByRole('button', { name: 'Approve the words' })
    expect(stepLine('Approve the words').textContent).toContain('Person')
    expect(stepLine('Approve the words').textContent).toContain('AOMC approves or rejects, by name.')
    expect(stepLine('Approve the words').textContent).toContain('Waiting · 0 of 3 drafts decided by a person. 0 sent.')
    expect(stepLine('Recheck').textContent).toContain('Not reached')
    expect(stepLine('Recheck').textContent).not.toContain('·')
    expect(stepLine('Recheck').textContent).not.toMatch(/\d\d:\d\d/)
    expect(stepLine('Lead agent').textContent).toContain('Done · The agent wrote findings.json.')
  })

  it('gives a step the mark of who does it, with its number, and says the word to a reader who cannot see the shape', async () => {
    await open()
    await drawer().findByRole('button', { name: 'Lead agent' })
    expect(within(stepLine('Lead agent')).getByText('AI', { selector: '.sr-only' })).toBeTruthy()
    expect(stepLine('Lead agent').querySelector('.dx-stepmark')?.textContent).toMatch(/^7/)
  })

  it('says what the three marks mean', async () => {
    await open()
    const terms = await drawer().findAllByRole('term')
    expect(terms.map((term) => term.textContent)).toEqual(['Code · deterministic', 'AI (Claude) · non-deterministic', 'A person'])
  })

  it('says that the code\'s phase still runs when the AI is down, and leads to this run\'s logs, closing the panel on the way', async () => {
    await open()
    expect(await drawer().findByText(/If the AI is down, the code's phase still runs and the board still fills\./)).toBeTruthy()
    const link = drawer().getByRole('link', { name: 'Open this run\'s logs' })
    expect(link.getAttribute('href')).toBe('#/logs')
    fireEvent.click(link)
    await waitFor(() => expect(gone()).toBeNull())
    expect(window.location.hash).toBe('#/logs')
  })

  it('says that the steps could not be read, with the server\'s sentence, when they could not', async () => {
    await open({ 'GET /api/pipeline': { status: 409, json: { error: { code: 'unreadable', message: 'The run file could not be read.' } } } })
    expect(await drawer().findByText(/The steps of the run could not be read: The run file could not be read\./)).toBeTruthy()
    expect(drawer().queryAllByRole('region')).toHaveLength(0)
  })
})

describe('Run steps: closing, and the output of one step', () => {
  it('closes with its ×, and the strip\'s button says it is no longer pressed', async () => {
    await open()
    fireEvent.click(drawer().getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(gone()).toBeNull())
    expect(strip().getAttribute('aria-pressed')).toBe('false')
  })

  it('closes with Escape', async () => {
    await open()
    pressEscape()
    await waitFor(() => expect(gone()).toBeNull())
  })

  it('opens the output of a step in a dialog of its own, after the panel has closed: never a dialog inside a dialog', async () => {
    await open()
    fireEvent.click(await drawer().findByRole('button', { name: 'Approve the words' }))
    const output = within(await screen.findByRole('dialog', { name: 'Step 13: Approve the words' }))
    expect(gone()).toBeNull()
    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    expect(output.getByText('AOMC approves or rejects, by name.')).toBeTruthy()
  })

  it('says that workflow.json writes nothing for a step it writes nothing for', async () => {
    await open({ 'GET /api/pipeline': { json: aRunPipeline({ steps: [aStep({ production: null, dies_without: null }), ...someSteps().slice(1)] }) } })
    fireEvent.click(await drawer().findByRole('button', { name: 'Start' }))
    const output = within(await screen.findByRole('dialog', { name: 'Step 1: Start' }))
    expect(output.getAllByText('Not written in workflow.json.')).toHaveLength(2)
  })

  it('leaves the output dialog closable on its own, and the panel stays closed', async () => {
    await open()
    fireEvent.click(await drawer().findByRole('button', { name: 'Start' }))
    const output = await screen.findByRole('dialog', { name: 'Step 1: Start' })
    fireEvent(output, new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('shows the steps of the day the address names, read as the screens read them', async () => {
    window.history.replaceState(null, '', '/?day=best_case#/run')
    const page = await open()
    await drawer().findByRole('button', { name: 'Start' })
    expect(page.server.asked()).toContain('GET /api/pipeline?day=best_case')
    window.history.replaceState(null, '', '/')
  })
})

describe('Run steps: the steps of the run, while the server has not yet answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says that it is reading the steps until the server answers, and then draws them', async () => {
    await open({ 'GET /api/pipeline': { json: aRunPipeline(), delayMs: LATE_MS } })
    expect(drawer().getByText('Reading the steps of the run.')).toBeTruthy()
    expect(drawer().queryAllByRole('region')).toHaveLength(0)
    await tick(LATE_MS)
    expect(await drawer().findByRole('button', { name: 'Approve the words' })).toBeTruthy()
  })
})
