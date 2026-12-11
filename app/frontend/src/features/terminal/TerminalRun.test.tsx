import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { refusal } from '../../test/refusal'
import { LATE_MS, tick } from '../../test/time'
import { printed } from './test/answers'
import { dock, linesSent, lineInput, opened, typeLine } from './test/terminalPage'

const LINE = 'python3 -m premarket status practice'
const SENT = { 'POST /api/terminal': { json: printed() } }
const ready = async (options: Parameters<typeof opened>[0] = {}) => {
  const page = await opened({ name: 'Ana Ruiz', ...options })
  await dock().findByText(/A line may be one of these/)
  return page
}

describe('the Terminal runs one line at a time, as a saved person', () => {
  it('sends the line with the saved name, and no day when the address names none, and shows what it printed and how it ended', async () => {
    const page = await ready({ answers: SENT })
    typeLine(LINE)
    expect(await dock().findByText('Step 12 waits for a person.')).toBeTruthy()
    expect(linesSent(page)).toEqual([{ line: LINE, by: 'Ana Ruiz' }])
    expect(dock().getByText('exit 0 · 2 s')).toBeTruthy()
    expect(lineInput()).toHaveProperty('value', '')
  })

  it('sends the day the address names', async () => {
    const page = await ready({ answers: SENT, search: '?day=best_case' })
    typeLine(LINE)
    await dock().findByText('Step 12 waits for a person.')
    expect(linesSent(page)).toEqual([{ day: 'best_case', line: LINE, by: 'Ana Ruiz' }])
  })

  it('sends nothing for an empty line', async () => {
    const page = await ready({ answers: SENT })
    typeLine('   ')
    expect(linesSent(page)).toHaveLength(0)
  })

  it('shows the server\'s sentence for a refusal word for word, and no output with it', async () => {
    await ready({ answers: { 'POST /api/terminal': refusal(403, 'Approving is for a named person in the app. Logged.') } })
    typeLine('python3 -m premarket send practice')
    const session = within(await dock().findByRole('list', { name: 'Lines run in this panel' }))
    expect(await session.findByText('Approving is for a named person in the app. Logged.')).toBeTruthy()
    expect(session.getByText('python3 -m premarket send practice')).toBeTruthy()
    expect(session.queryByText(/exit \d/)).toBeNull()
  })

  it('says that the output is cut when the server says it was, and that what follows is its end', async () => {
    await ready({ answers: { 'POST /api/terminal': { json: printed({ output: 'the last of a long output', truncated: true }) } } })
    typeLine(LINE)
    expect(await dock().findByText('The command printed more than this: what follows is its end.')).toBeTruthy()
    expect(dock().getByText('the last of a long output')).toBeTruthy()
  })

  it('says what a question cost as the server wrote it, and leaves the cost out when none was recorded', async () => {
    let cost: string | null = '$0.04'
    await ready({ answers: { 'POST /api/terminal': () => ({ json: printed({ output: `Answer at ${String(cost)}.`, cost_usd: cost }) }) } })
    typeLine('claude -p "How does the day stand?"')
    expect(await dock().findByText('Cost $0.04, as Claude Code estimates it.')).toBeTruthy()
    cost = null
    typeLine(LINE)
    await dock().findByText('Answer at null.')
    expect(dock().queryAllByText(/^Cost /)).toHaveLength(1)
  })

  it('keeps every line of the session, oldest first', async () => {
    let answer = 'First output.'
    await ready({ answers: { 'POST /api/terminal': () => ({ json: printed({ output: answer }) }) } })
    typeLine(LINE)
    await dock().findByText('First output.')
    answer = 'Second output.'
    typeLine('python3 -m premarket clocks practice')
    await dock().findByText('Second output.')
    expect(dock().getByRole('list', { name: 'Lines run in this panel' }).textContent).toMatch(/First output\..*Second output\./)
  })

  it('says what the page was told when the server could not be reached, and that it is not known whether the line ran, never as a refusal', async () => {
    await ready({ answers: { 'POST /api/terminal': 'unreachable' } })
    typeLine(LINE)
    const session = within(await dock().findByRole('list', { name: 'Lines run in this panel' }))
    expect(session.getByText(LINE)).toBeTruthy()
    expect(session.getByText('The app could not reach the server. Check that it is still running.')).toBeTruthy()
    expect(session.getByText('Whether the line ran is not known.')).toBeTruthy()
    expect(session.queryByText('Refused.')).toBeNull()
    expect(session.getAllByRole('listitem')[0]?.hasAttribute('data-refused')).toBe(false)
  })

  it('says that a line printed nothing when its output is empty, rather than leave a blank box', async () => {
    await ready({ answers: { 'POST /api/terminal': { json: printed({ output: '' }) } } })
    typeLine(LINE)
    expect(await dock().findByText('It printed nothing.')).toBeTruthy()
  })

  it('cannot run a line while nobody has said who they are, says why, and opens the form where a person says it', async () => {
    const page = await opened({ answers: SENT })
    await dock().findByText(/A line may be one of these/)
    expect(lineInput().hasAttribute('disabled')).toBe(true)
    expect(dock().getByText('Say who you are first: every line runs under a saved name.')).toBeTruthy()
    typeLine(LINE)
    expect(linesSent(page)).toHaveLength(0)
    fireEvent.click(dock().getByRole('button', { name: 'Say who you are' }))
    expect(await screen.findByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
  })
})

describe('the Terminal while a line runs', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('keeps the input off while a line runs, says so, and gives the keyboard back when it is done', async () => {
    await ready({ answers: { 'POST /api/terminal': { json: printed(), delayMs: LATE_MS } } })
    typeLine(LINE)
    expect(await dock().findByText('Running the line.')).toBeTruthy()
    expect(lineInput().hasAttribute('disabled')).toBe(true)
    expect(dock().queryByText('Step 12 waits for a person.')).toBeNull()
    await tick(LATE_MS)
    await dock().findByText('Step 12 waits for a person.')
    await waitFor(() => expect(lineInput().hasAttribute('disabled')).toBe(false))
    expect(document.activeElement).toBe(lineInput())
    expect(dock().queryByText('Running the line.')).toBeNull()
  })

  it('waits for the server to end a line however long it runs, and never gives up on its own: the server stops a line itself', async () => {
    const eleven = 660_000
    const page = await ready({ answers: { 'POST /api/terminal': { json: printed(), delayMs: eleven + LATE_MS } } })
    typeLine(LINE)
    await dock().findByText('Running the line.')
    await tick(eleven + LATE_MS)
    await dock().findByText('Step 12 waits for a person.')
    expect(dock().queryByText('The server took too long to answer. Try again.')).toBeNull()
    expect(page.server.seen.filter((one) => one.method === 'POST').map((one) => one.signal?.aborted)).toEqual([false])
  })

  it('sends a line once, even when Enter is pressed again while it runs', async () => {
    const page = await ready({ answers: { 'POST /api/terminal': { json: printed(), delayMs: LATE_MS } } })
    typeLine(LINE)
    await dock().findByText('Running the line.')
    typeLine(LINE)
    expect(linesSent(page)).toHaveLength(1)
    await tick(LATE_MS)
    await dock().findByText('Step 12 waits for a person.')
    expect(linesSent(page)).toHaveLength(1)
  })
})
