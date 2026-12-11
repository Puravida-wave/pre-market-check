import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aMeta, DAYS } from '../../test/meta'
import { cellsOf, part } from '../../test/parts'
import { answer } from '../../test/screen'
import { openSettings } from './test/settingsPage'

const rowOf = (name: RegExp) => part('Days').getByRole('row', { name })

// docs/dashboard/contract.md, Settings: "the days: every day under inputs/ with what it is about, its trading date and whether it has run (from `days`
// of `GET /meta`), a click opens one."
describe('Settings: the days of the desk, and a click opens one', () => {
  it('lists every day with what it is about, its trading date and whether it has run, and marks the one that is open', async () => {
    await openSettings()
    const open = rowOf(/^practice shown now/)
    expect(cellsOf(open)).toEqual(['The practice morning: the 22 sample files as they arrived, every market judged at one time', '2026-11-04', 'Has run'])
    expect(cellsOf(rowOf(/^best_case /))).toEqual(['A clean morning. The agent has almost nothing to do', '2026-11-04', 'Not run yet'])
    expect(within(open).getAllByRole('button').map((button) => button.textContent)).toEqual(['practice'])
  })

  it('says "A day of the desk" for a day with no description and "Not given" for a day with no trading date, never a blank', async () => {
    const held = { name: 'held_out', about: null, trading_date: null, has_run: false, sample: true }
    await openSettings({}, { answers: { 'GET /api/meta': { json: aMeta({ days: [...DAYS.slice(0, 2), held] }) } } })
    expect(cellsOf(rowOf(/^held_out /))).toEqual(['A day of the desk', 'Not given', 'Not run yet'])
  })

  it('opens the day that is clicked: the address names it, every screen reads it, and the table marks it as shown now', async () => {
    const page = await openSettings()
    fireEvent.click(part('Days').getByRole('button', { name: 'Open the day best_case' }))
    await waitFor(() => expect(window.location.search).toBe('?day=best_case'))
    // The screens read the day that is open: Settings is read for it, and says so when it has.
    expect(await screen.findByRole('row', { name: /^best_case shown now/ })).toBeTruthy()
    expect(part('Days').getByRole('button', { name: 'Open the day practice' })).toBeTruthy()
    await waitFor(() => expect(page.server.asked()).toContain('GET /api/controls?day=best_case'))
    expect(answer()).not.toBe('')
  })

  it('opens the day shown now in the panel on the right, with what it says of it, and gives the keyboard back to its row when it is closed', async () => {
    await openSettings()
    const opener = within(rowOf(/^practice shown now/)).getByRole('button', { name: 'practice' })
    opener.focus()
    fireEvent.click(opener)
    const panel = within(await screen.findByRole('dialog', { name: 'practice' }))
    expect(panel.getByText('About')).toBeTruthy()
    expect(panel.getByText('The practice morning: the 22 sample files as they arrived, every market judged at one time')).toBeTruthy()
    expect(panel.getByText('2026-11-04')).toBeTruthy()
    expect(panel.getByText('Has run')).toBeTruthy()
    expect(panel.getByText('It is the day every screen shows now.')).toBeTruthy()
    fireEvent(screen.getByRole('dialog', { name: 'practice' }), new Event('cancel', { cancelable: true }))
    expect(document.activeElement).toBe(opener)
  })

  it('names the day the address names as shown now, though the desk opened on another', async () => {
    await openSettings({}, { search: '?day=live' })
    expect(rowOf(/^live shown now/)).toBeTruthy()
    expect(screen.queryByRole('row', { name: /^practice shown now/ })).toBeNull()
  })

  it('says the server listed no day when it listed none, in one plain line', async () => {
    await openSettings({}, { answers: { 'GET /api/meta': { json: aMeta({ days: [] }) } } })
    expect(part('Days').getByText('The server listed no day.')).toBeTruthy()
    expect(part('Days').queryByRole('table')).toBeNull()
  })
})
