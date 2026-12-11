import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aControls } from '../../test/controls'
import { pageOver } from '../../test/page'
import { RecheckDialog } from './RecheckDialog'

const recheck = async (controls = aControls()) => {
  const page = pageOver({ 'GET /api/controls': { json: controls } })
  render(<RecheckDialog open onClose={() => undefined} start={() => undefined} />, { wrapper: page.wrapper })
  return within(await screen.findByRole('dialog', { name: 'Recheck' }))
}

describe('the Recheck dialog says what a recheck is: the agents again, on Claude, under the run\'s limits', () => {
  it('says that it starts the agents, as Run the agents does, that they use Claude and change no state, and says nothing of ./pm', async () => {
    const dialog = await recheck()
    expect(dialog.getByText(/^The recheck starts the agents again, as Run the agents does\. They use Claude/)).toBeTruthy()
    expect(dialog.getByText(/They change no state and send nothing: a person decides\./)).toBeTruthy()
    expect(screen.getByRole('dialog', { name: 'Recheck' }).textContent).not.toContain('./pm')
  })

  it('says what a run is allowed, from the same field of the controls as the dialog of Run the agents, as the server gave it', async () => {
    const dialog = await recheck()
    expect(await dialog.findByText('A run is allowed 100 turns, 30 minutes and $10.00. Model: claude-opus-5-5.')).toBeTruthy()
    expect(dialog.getByText("The cost is Claude Code's estimate, not a bill.")).toBeTruthy()
  })

  it('says the limits could not be read, in the server\'s sentence, and never invents a limit', async () => {
    const controls = aControls({ run_limits: null, problems: [{ part: 'run_limits', sentence: 'config/jobcard.json could not be read.' }] })
    const dialog = await recheck(controls)
    expect(await dialog.findByText('config/jobcard.json could not be read.')).toBeTruthy()
    expect(dialog.queryByText(/A run is allowed/)).toBeNull()
  })
})
