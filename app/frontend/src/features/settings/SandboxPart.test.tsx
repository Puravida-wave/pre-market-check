import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aRealMeta } from '../../test/meta'
import { part } from '../../test/parts'
import { main } from '../../test/screen'
import { LATE_MS, tick } from '../../test/time'
import { aResetAnswer, aSavedRun } from '../tools/test/answers'
import { openSettings } from './test/settingsPage'

const SAVED = 'POST /api/sandbox/saved-run'
const RESET = 'POST /api/sandbox/reset'
const ANSWERS = { [SAVED]: { json: aSavedRun() }, [RESET]: { json: aResetAnswer() } }

describe('Settings: the sandbox copy has its own tools, and only the sandbox has them', () => {
  it('offers both tools in sandbox mode', async () => {
    await openSettings({}, { answers: ANSWERS })
    expect(part('The sandbox copy').getByRole('button', { name: 'Load the saved run' })).toBeTruthy()
    expect(part('The sandbox copy').getByRole('button', { name: 'Make the copy again' })).toBeTruthy()
  })

  it('offers neither on the real record, where there is no copy to load into or to make again', async () => {
    await openSettings({}, { answers: { 'GET /api/meta': { json: aRealMeta() } } })
    await waitFor(() => expect(screen.queryByRole('region', { name: 'The sandbox copy' })).toBeNull())
    expect(screen.queryByRole('button', { name: 'Load the saved run' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Make the copy again' })).toBeNull()
  })

  it('loads the saved run at once, asking no name, for the day the address names, and says what the server said under the bar', async () => {
    const page = await openSettings({}, { search: '?day=best_case', answers: ANSWERS })
    fireEvent.click(part('The sandbox copy').getByRole('button', { name: 'Load the saved run' }))
    expect(await screen.findByText(/^The saved run is loaded into the sandbox copy\./)).toBeTruthy()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(page.server.sent(SAVED)).toEqual([{ day: 'best_case' }])
    expect(screen.getByText('runs/practice').tagName).toBe('LI')
  })

  it('asks for a name before it makes the copy again, and says what is thrown away; sends nothing when cancelled', async () => {
    const page = await openSettings({}, { answers: ANSWERS })
    fireEvent.click(part('The sandbox copy').getByRole('button', { name: 'Make the copy again' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Make the copy again' }))
    expect(dialog.getByText('The copy is made again from the repo. What was decided in the old copy goes with it.')).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Make the copy again' })).toBeNull())
    expect(page.server.sent(RESET)).toEqual([])
  })

  it('makes the copy again under the name given, and says when it was made', async () => {
    const page = await openSettings({}, { answers: ANSWERS })
    fireEvent.click(part('The sandbox copy').getByRole('button', { name: 'Make the copy again' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Make the copy again' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Make the copy again' }))
    expect(await screen.findByText(/^The sandbox was made again from the repo at /)).toBeTruthy()
    expect(page.server.sent(RESET)).toEqual([{ by: 'Ana Ruiz' }])
  })

  it('shows the server\'s sentence after "Refused:" when it will not make the copy again, and keeps the buttons for another try', async () => {
    const refusal = { status: 403, json: { error: { code: 'person_not_saved', message: 'Dana Fox is not a saved person.' } } }
    await openSettings({}, { answers: { ...ANSWERS, [RESET]: refusal } })
    fireEvent.click(part('The sandbox copy').getByRole('button', { name: 'Make the copy again' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Make the copy again' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Dana Fox' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Make the copy again' }))
    expect(await screen.findByText('Refused: Dana Fox is not a saved person.')).toBeTruthy()
    expect(main().getByRole('button', { name: 'Make the copy again' })).toBeTruthy()
  })
})

describe('Settings: a sandbox tool whose answer comes late', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('does not start a second tool while one is working: both buttons say so and nothing more is sent', async () => {
    const page = await openSettings({}, { answers: { ...ANSWERS, [SAVED]: { json: aSavedRun(), delayMs: LATE_MS } } })
    const sandbox = part('The sandbox copy')
    fireEvent.click(sandbox.getByRole('button', { name: 'Load the saved run' }))
    await waitFor(() => expect(sandbox.getByRole('button', { name: 'Make the copy again' }).getAttribute('aria-disabled')).toBe('true'))
    fireEvent.click(sandbox.getByRole('button', { name: 'Make the copy again' }))
    expect(screen.queryByRole('dialog', { name: 'Make the copy again' })).toBeNull()
    expect(screen.queryByText(/^The saved run is loaded into the sandbox copy\./)).toBeNull()
    await tick(LATE_MS)
    await screen.findByText(/^The saved run is loaded into the sandbox copy\./)
    expect(page.server.sent(SAVED)).toHaveLength(1)
    expect(page.server.sent(RESET)).toEqual([])
  })
})
