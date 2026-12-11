import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pickDay } from '../../lib/day'
import { aRealMeta } from '../../test/meta'
import { LATE_MS, tick } from '../../test/time'
import { aChecksRun } from './test/answers'
import { CHECKS, open, openDialog, typeName } from './test/toolsPage'

describe('a tool is a button on its screen: it asks the name it runs under, then says what the server said', () => {
  it('sends nothing until the dialog\'s main button, and nothing when the dialog is cancelled', async () => {
    const page = open()
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: CHECKS })).toBeNull())
    expect(page.server.sent('POST /api/checks')).toEqual([])
  })

  it('says what runs and where, and asks for no cost: the code\'s checks, on the copy', async () => {
    open()
    const dialog = await openDialog()
    expect(await dialog.findByText('The code\'s checks run: no AI and no cost. They run on the sandbox copy.')).toBeTruthy()
  })

  it('runs the checks for the day the address names under the name given, says each line the server gave, and reads the screens again', async () => {
    const page = open({}, '?day=best_case')
    const before = () => page.server.asked().filter((asked) => asked.startsWith('GET /api/pipeline')).length
    const dialog = await openDialog()
    const reads = before()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    expect((await screen.findByText('Step 1: The clock says 07:45.')).tagName).toBe('LI')
    expect(screen.getByText('The checks ran. Run practice-20261104T075000Z.')).toBeTruthy()
    expect(page.server.sent('POST /api/checks')).toEqual([{ day: 'best_case', by: 'Ana Ruiz' }])
    await waitFor(() => expect(before()).toBeGreaterThan(reads))
  })

  it('names no day when the address names none: the server then means the day the desk opened on', async () => {
    const page = open()
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    await screen.findByText('Step 1: The clock says 07:45.')
    expect(page.server.sent('POST /api/checks')).toEqual([{ by: 'Ana Ruiz' }])
  })

  it('in the sandbox, judges the day at the time of day given, and at its own clock when none is', async () => {
    const page = open()
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.change(await dialog.findByLabelText('Judge the day at (optional)'), { target: { value: '14:15' } })
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    await waitFor(() => expect(page.server.sent('POST /api/checks')).toEqual([{ by: 'Ana Ruiz', at: '14:15' }]))
  })

  it('on the real record, asks no time of day and says the checks run on the repo: the day is judged at its own clock', async () => {
    open({ 'GET /api/meta': { json: aRealMeta() } })
    const dialog = await openDialog()
    await waitFor(() => expect(dialog.getByText('The code\'s checks run: no AI and no cost. They run on the repo, as ./pm run does.')).toBeTruthy())
    expect(dialog.queryByLabelText('Judge the day at (optional)')).toBeNull()
  })

  it('asks for a name before it sends, in words, and sends nothing without one', async () => {
    const page = open()
    const dialog = await openDialog()
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    expect((await dialog.findByRole('alert')).textContent).toBe('Type your name. A decision always needs a person.')
    expect(page.server.sent('POST /api/checks')).toEqual([])
  })

  it('starts the next dialog from the name said last', async () => {
    open()
    const first = await openDialog()
    typeName(first, 'Ana Ruiz')
    fireEvent.click(first.getByRole('button', { name: CHECKS }))
    await screen.findByText('Step 1: The clock says 07:45.')
    const again = await openDialog()
    expect(again.getByLabelText('Your name')).toHaveProperty('value', 'Ana Ruiz')
  })

  it('shows the server\'s own sentence when a tool is refused, and says it was refused', async () => {
    open({ 'POST /api/checks': { status: 403, json: { error: { code: 'person_not_saved', message: 'Dana Fox is not a saved person.' } } } })
    const dialog = await openDialog()
    typeName(dialog, 'Dana Fox')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    expect(await screen.findByText('Refused: Dana Fox is not a saved person.')).toBeTruthy()
  })

  it('says a failure that is not a refusal in the words of the page\'s client, and does not call it a refusal', async () => {
    open({ 'POST /api/checks': 'unreachable' })
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    const status = await screen.findByRole('status', { name: 'What the last tool said' })
    await waitFor(() => expect(status.textContent).not.toBe(''))
    expect(status.textContent).not.toContain('Refused:')
  })

  it('takes what it said away when Dismiss is pressed', async () => {
    open()
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    await screen.findByText('Step 1: The clock says 07:45.')
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
    await waitFor(() => expect(screen.queryByText('Step 1: The clock says 07:45.')).toBeNull())
  })

  it('gives the keyboard back to the button that opened the dialog', async () => {
    open()
    const opener = await screen.findByRole('button', { name: CHECKS })
    opener.focus()
    fireEvent.click(opener)
    const dialog = within(await screen.findByRole('dialog', { name: CHECKS }))
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })
})

describe('a tool while the server works', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is working while the server works, and keeps its result when another day is opened', async () => {
    open({ 'POST /api/checks': { json: aChecksRun(), delayMs: LATE_MS } })
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    expect(await screen.findByText('Running the checks.')).toBeTruthy()
    expect((await screen.findAllByRole('button', { name: 'Running the checks…' }))[0]?.getAttribute('aria-disabled')).toBe('true')
    expect(screen.queryByText('Step 1: The clock says 07:45.')).toBeNull()
    await tick(LATE_MS)
    await screen.findByText('Step 1: The clock says 07:45.')
    act(() => pickDay('best_case'))
    expect(await screen.findByText('Step 1: The clock says 07:45.')).toBeTruthy()
  })

  it('does not start a second tool while one works: its button is off, and says why', async () => {
    const page = open({ 'POST /api/checks': { json: aChecksRun(), delayMs: LATE_MS } })
    const dialog = await openDialog()
    typeName(dialog, 'Ana Ruiz')
    fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
    await screen.findByText('Running the checks.')
    const button = await screen.findByRole('button', { name: 'Running the checks…' })
    expect(button.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(button)
    expect(screen.queryByRole('dialog', { name: CHECKS })).toBeNull()
    expect(screen.queryByText('Step 1: The clock says 07:45.')).toBeNull()
    await tick(LATE_MS)
    await screen.findByText('Step 1: The clock says 07:45.')
    expect(page.server.sent('POST /api/checks')).toHaveLength(1)
  })
})
