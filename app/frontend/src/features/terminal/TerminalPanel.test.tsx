import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { refusal } from '../../test/refusal'
import { LATE_MS, tick } from '../../test/time'
import { AVAILABLE, aTerminal, printed } from './test/answers'
import { dock, framed, lineInput, opened, stripButton, typeLine } from './test/terminalPage'

const READ_ONLY = 'Read-only. Same guard as the agents: no approving, sending or changing limits. Every command is logged.'
const answering = (state = aTerminal()) => ({ answers: { 'GET /api/terminal': { json: state } } })

describe('the Terminal, docked at the foot of the page', () => {
  it('is not there until Terminal is pressed in the run strip, and then says in the contract\'s words what it is', async () => {
    framed()
    expect(screen.queryByRole('region', { name: 'Terminal' })).toBeNull()
    fireEvent.click(stripButton())
    expect(await screen.findByRole('heading', { level: 2, name: /Terminal/ })).toBeTruthy()
    expect(dock().getByText(READ_ONLY)).toBeTruthy()
    expect(dock().getByRole('button', { name: 'Hide' })).toBeTruthy()
    expect(dock().getByRole('button', { name: 'Close' })).toBeTruthy()
    expect(stripButton().getAttribute('aria-pressed')).toBe('true')
  })

  it('lists the lines the guard allows, each with the words the server gives for it', async () => {
    await opened()
    const allowed = within(await dock().findByRole('list', { name: 'Lines the guard allows' }))
    expect(allowed.getByText('python3 -m premarket status practice')).toBeTruthy()
    expect(allowed.getByText(/where the day stands/)).toBeTruthy()
    expect(allowed.getByText(/ask Claude a question about the day/)).toBeTruthy()
  })

  it('shows the lines typed before: who typed it, when and how it ended, or the guard\'s sentence for a refusal', async () => {
    await opened()
    const earlier = await dock().findByRole('list', { name: 'Lines typed earlier' })
    expect(earlier.textContent).toContain('Ana Ruiz · 07:50 · exit 0 · 1 s')
    expect(within(earlier).getByText('Approving is for a named person in the app.')).toBeTruthy()
    expect(within(earlier).getByText('Tom Baker · 07:51')).toBeTruthy()
  })

  it('says that a refused line has no sentence on record, rather than leave it as a bare refusal', async () => {
    const [ran] = aTerminal().history ?? []
    if (ran === undefined) throw new Error('The sample terminal has no history.')
    await opened(answering(aTerminal({ history: [{ ...ran, allowed: false, sentence: null, exit: null, seconds: null }] })))
    expect(await dock().findByText("The guard's sentence is not recorded.")).toBeTruthy()
    expect(dock().getByText('Refused.')).toBeTruthy()
  })

  it('says that no line has been typed yet, rather than draw an empty list, when the server gave none', async () => {
    await opened(answering(aTerminal({ history: [] })))
    expect(await dock().findByText('No line has been typed in the Terminal yet.')).toBeTruthy()
    expect(dock().queryByRole('list', { name: 'Lines typed earlier' })).toBeNull()
  })

  it('says it when a part of the log has a refusal and a time that were not recorded, never as a blank', async () => {
    const [ran] = aTerminal().history ?? []
    if (ran === undefined) throw new Error('The sample terminal has no history.')
    await opened(answering(aTerminal({ history: [{ ...ran, by: null, at: null, exit: null, seconds: null }] })))
    const earlier = await dock().findByRole('list', { name: 'Lines typed earlier' })
    expect(earlier.textContent).toContain('who not recorded · when not recorded · exit not recorded · how long not recorded')
  })

  it('says that a question to Claude cannot be asked, and that the server did not say why, when it gave no sentence', async () => {
    await opened(answering(aTerminal({ claude: { ...AVAILABLE, available: false } })))
    expect(await dock().findByText('A question to Claude cannot be asked now, and the server did not say why.')).toBeTruthy()
  })

  it('says why a question to Claude cannot be asked, in the runner\'s sentence, and still takes a command of the engine', async () => {
    await opened({ name: 'Ana Ruiz', ...answering(aTerminal({ claude: { ...AVAILABLE, available: false, sentence: 'Claude Code is not signed in.' } })) })
    expect(await dock().findByText('Claude Code is not signed in.')).toBeTruthy()
    expect(lineInput().hasAttribute('disabled')).toBe(false)
  })

  it('says that what it may run could not be read, with the server\'s sentence, and still lets a person type', async () => {
    await opened({ name: 'Ana Ruiz', answers: { 'GET /api/terminal': refusal(409, 'The guard file could not be read.') } })
    expect(await dock().findByText(/^What the Terminal may run could not be read: The guard file could not be read\./)).toBeTruthy()
    expect(lineInput().hasAttribute('disabled')).toBe(false)
  })

  it('says that the lines typed earlier could not be read, in the server\'s sentence, and does not draw them as none', async () => {
    await opened(answering(aTerminal({ history: null, problems: [{ part: 'history', sentence: 'The desk log could not be read.' }] })))
    expect(await dock().findByText('The lines typed earlier could not be read: The desk log could not be read.')).toBeTruthy()
    expect(dock().queryByRole('list', { name: 'Lines typed earlier' })).toBeNull()
  })

  it('says what the server said of a log it read in part, above the lines it could read', async () => {
    await opened(answering(aTerminal({ problems: [{ part: 'history', sentence: '2 lines of the desk log could not be read and are left out.' }] })))
    expect(await dock().findByText('2 lines of the desk log could not be read and are left out.')).toBeTruthy()
    expect(dock().getByRole('list', { name: 'Lines typed earlier' })).toBeTruthy()
  })

  it('says that whether a question to Claude can be asked could not be read, and still takes a command of the engine', async () => {
    const state = aTerminal({ claude: null, problems: [{ part: 'claude', sentence: 'The job card could not be read.' }] })
    await opened({ name: 'Ana Ruiz', ...answering(state) })
    expect(await dock().findByText('Whether a question to Claude can be asked could not be read: The job card could not be read.')).toBeTruthy()
    expect(lineInput().hasAttribute('disabled')).toBe(false)
  })
})

describe('the Terminal hides with its lines and closes without them', () => {
  const asked = (page: ReturnType<typeof framed>) => page.server.asked().filter((one) => one === 'GET /api/terminal').length

  it('hides without losing the lines of the session, and ends the session when it is closed', async () => {
    const page = await opened({ name: 'Ana Ruiz', answers: { 'POST /api/terminal': { json: printed({ output: 'A line of the session.' }) } } })
    await dock().findByText(READ_ONLY)
    typeLine('python3 -m premarket status practice')
    await dock().findByText('A line of the session.')
    fireEvent.click(dock().getByRole('button', { name: 'Hide' }))
    expect(screen.queryByRole('region', { name: 'Terminal' })).toBeNull()
    expect(stripButton().getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(stripButton())
    expect(dock().getByText('A line of the session.')).toBeTruthy()
    fireEvent.click(dock().getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Terminal' })).toBeNull())
    fireEvent.click(stripButton())
    await dock().findByText(READ_ONLY)
    expect(dock().queryByText('A line of the session.')).toBeNull()
    expect(asked(page)).toBe(2)
  })

  it('reads what the Terminal may run once while it is open, and not again for a line it ran or for being hidden', async () => {
    const page = await opened({ name: 'Ana Ruiz', answers: { 'POST /api/terminal': { json: printed() } } })
    await dock().findByText(/A line may be one of these/)
    typeLine('python3 -m premarket status practice')
    await dock().findByText('Step 12 waits for a person.')
    fireEvent.click(dock().getByRole('button', { name: 'Hide' }))
    fireEvent.click(stripButton())
    expect(asked(page)).toBe(1)
  })

  it('reads what the Terminal may run with no day: the guard and the log are the desk\'s, not a day\'s', async () => {
    const page = await opened({ search: '?day=best_case' })
    await dock().findByText(/A line may be one of these/)
    expect(page.server.asked().filter((one) => one.startsWith('GET /api/terminal'))).toEqual(['GET /api/terminal'])
  })
})

describe('the Terminal while the server has not yet said what it may run', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says that it is reading what the Terminal may run until the server answers', async () => {
    await opened({ answers: { 'GET /api/terminal': { json: aTerminal(), delayMs: LATE_MS } } })
    expect(dock().getByText('Reading what the Terminal may run.')).toBeTruthy()
    expect(dock().queryByText(/A line may be one of these/)).toBeNull()
    await tick(LATE_MS)
    expect(await dock().findByText(/A line may be one of these/)).toBeTruthy()
  })
})
