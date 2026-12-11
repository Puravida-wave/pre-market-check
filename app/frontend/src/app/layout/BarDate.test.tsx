import { fireEvent, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aMeta } from '../../test/meta'
import { dialogNamed } from '../../test/parts'
import { declarationsOf } from '../../test/css'
import { bar, openBar, wordsOf } from './test/barPage'
import layout from './layout.css?raw'

const DATE = 'Wednesday 4 November 2026'
const NAME = `practice is the day shown. Open the days. ${DATE}`

describe('the day and its date are one button in the bar', () => {
  it('holds the name of the day and its date, so that pressing the date opens the days as pressing the name does', async () => {
    await openBar()
    const button = await bar().findByRole('button', { name: NAME })
    await waitFor(() => expect(wordsOf(button)).toBe(`practice ${DATE}`))
    fireEvent.click(bar().getByText(DATE))
    expect(await dialogNamed('Open a day')).toBeTruthy()
  })

  it('keeps the name it had, "the day shown. Open the days", and adds the date to it', async () => {
    await openBar()
    expect(await bar().findByRole('button', { name: /^practice is the day shown\. Open the days/ })).toBeTruthy()
    expect(bar().getAllByRole('button', { name: /is the day shown/ })).toHaveLength(1)
  })

  it('leaves the date outside no button: nothing of it is plain text beside the button', async () => {
    await openBar()
    await waitFor(() => expect(bar().getByText(DATE).closest('button')).not.toBeNull())
  })

  it('names the day alone, with no date and no stray words, when the desk lists no date for it', async () => {
    const days = [{ name: 'practice', about: null, trading_date: null, has_run: false, sample: false }]
    await openBar({ 'GET /api/meta': { json: aMeta({ days }) } })
    const button = await bar().findByRole('button', { name: 'practice is the day shown. Open the days' })
    expect(wordsOf(button)).toBe('practice')
  })

  it('draws no chevron, arrow or icon, and says no popup: it is a button that opens a panel, never a dropdown', async () => {
    await openBar()
    const button = await bar().findByRole('button', { name: NAME })
    expect(button.querySelector('svg, img, [aria-hidden="true"]')).toBeNull()
    expect(wordsOf(button)).not.toMatch(/[▾▼⌄˅›»]/u)
    expect(button.hasAttribute('aria-haspopup')).toBe(false)
  })
})

describe('the day button looks like a button, in the way the other buttons of the dark bar do', () => {
  const day = declarationsOf(layout, '.dx-day')

  it('rests on a background of its own, never on nothing, so that it is seen as something to press', () => {
    expect(day?.get('background')).toBe('var(--bar-hover)')
    expect(day?.get('border')).toBe('none')
    expect(day?.get('cursor')).toBe('pointer')
  })

  it('changes its background when it is pointed at, with the shade the other buttons of the bar take', () => {
    expect(declarationsOf(layout, '.dx-day:hover')?.get('background')).toBe('var(--bar-here)')
  })

  it('lights the date when it is pointed at, so that the date and the name answer together', () => {
    expect(declarationsOf(layout, '.dx-day:hover .dx-date')?.get('color')).toBe('var(--bar-fg)')
  })
})
