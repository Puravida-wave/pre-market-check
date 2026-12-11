import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { aMeta } from '../../test/meta'
import { cellsOf, dialogNamed } from '../../test/parts'
import { bar, openBar, wordsOf } from './test/barPage'

const ABOUT = 'The practice morning: the 22 sample files as they arrived, every market judged at one time'
const shown = (day: string) => new RegExp(`^${day} is the day shown`)
const openDays = async () => {
  await openBar()
  const opener = await bar().findByRole('button', { name: shown('practice') })
  fireEvent.click(opener)
  return { opener, panel: await dialogNamed('Open a day') }
}

describe('the bar names the day that is open and opens the list of days', () => {
  beforeEach(() => window.history.replaceState(null, '', '/'))

  it('shows the name of the open day on a button, with its date in the same button', async () => {
    await openBar()
    const button = await bar().findByRole('button', { name: shown('practice') })
    expect(button.textContent?.startsWith('practice')).toBe(true)
    await waitFor(() => expect(wordsOf(button)).toBe('practice Wednesday 4 November 2026'))
  })

  it('opens the days in the panel on the right, as Settings lists them: the day, what it is about, its trading date and whether it has run', async () => {
    const { panel } = await openDays()
    expect(screen.getByRole('dialog', { name: 'Open a day' }).classList.contains('side')).toBe(true)
    expect(panel.getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Day', 'About', 'Trading date', 'Run'])
    expect(cellsOf(panel.getByRole('row', { name: /^practice shown now/ }))).toEqual([ABOUT, '2026-11-04', 'Has run'])
    const clean = ['A clean morning. The agent has almost nothing to do', '2026-11-04', 'Not run yet']
    expect(cellsOf(panel.getByRole('row', { name: /^best_case / }))).toEqual(clean)
    expect(cellsOf(panel.getByRole('row', { name: /^live / }))).toEqual(['A day of the desk', '2026-11-05', 'Has run'])
  })

  it('gives the trading date and the run the room their words need: they keep to one line, so "Not run yet" is never over three', async () => {
    const { panel } = await openDays()
    for (const words of ['2026-11-04', 'Has run', 'Not run yet']) {
      expect(panel.getAllByRole('cell', { name: words })[0]?.classList.contains('dx-one-line')).toBe(true)
    }
    expect(panel.getByRole('columnheader', { name: 'Run' }).classList.contains('dx-one-line')).toBe(true)
  })

  it('marks the open day as shown now and gives it no button: nothing is opened from it, so no panel opens inside the panel', async () => {
    const { panel } = await openDays()
    expect(panel.getByRole('row', { name: /^practice shown now/ }).querySelector('button')).toBeNull()
    expect(panel.getAllByRole('button', { name: /^Open the day / }).map((button) => button.textContent)).toEqual(['best_case', 'live'])
  })

  it('opens the day that is clicked, once: the address names it, the panel closes and the bar names the day', async () => {
    const { panel } = await openDays()
    fireEvent.click(panel.getByRole('button', { name: 'Open the day best_case' }))
    await waitFor(() => expect(window.location.search).toBe('?day=best_case'))
    await waitFor(() => expect(document.querySelector('dialog[open]')).toBeNull())
    expect(await bar().findByRole('button', { name: shown('best_case') })).toBeTruthy()
  })

  it('gives the keyboard back to the button in the bar when the panel is closed with Escape', async () => {
    const { opener } = await openDays()
    opener.focus()
    fireEvent(screen.getByRole('dialog', { name: 'Open a day' }), new Event('cancel', { cancelable: true }))
    expect(document.activeElement).toBe(opener)
  })

  it('has no dropdown, menu or list box, and sets no popup or expanded state on the button', async () => {
    const { opener } = await openDays()
    expect(screen.queryByRole('combobox')).toBeNull()
    expect(screen.queryByRole('menu')).toBeNull()
    expect(screen.queryByRole('listbox')).toBeNull()
    expect(opener.hasAttribute('aria-haspopup')).toBe(false)
    expect(opener.hasAttribute('aria-expanded')).toBe(false)
  })

  it('says, in the one line Settings uses, that the server listed no day, and still names the open day on the button', async () => {
    await openBar({ 'GET /api/meta': { json: aMeta({ days: [] }) } })
    fireEvent.click(await bar().findByRole('button', { name: shown('practice') }))
    expect((await dialogNamed('Open a day')).getByText('The server listed no day.')).toBeTruthy()
    expect(wordsOf(bar().getByRole('button', { name: shown('practice') }))).toContain('practice')
  })
})
