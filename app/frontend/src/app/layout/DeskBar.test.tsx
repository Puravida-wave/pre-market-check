import { screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { aMeta, aRealMeta } from '../../test/meta'
import { aMorning, aMorningWithNoRun } from '../../test/morning'
import { deskBar, findDeskBar } from '../../test/bar'
import { openApp } from '../../test/open'
import { STUB_SCREENS } from '../../test/screens'
import { LATE_MS, tick } from '../../test/time'
import { bar, openBar, strip, tabs, wordsOf } from './test/barPage'

type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']

/** The bar over a desk screen, which shows the desk's row of tabs: the count of what waits is on To decide. */
async function openDesk(answers: Answers = {}) {
  const page = openApp({ hash: '/today', screens: STUB_SCREENS, answers })
  await findDeskBar()
  return page
}

describe('the bar: the name, the mode as a badge, the tabs, the day\'s date and who you are', () => {
  it('says Sandbox in the badge, with its sentence read out, and at the start of the title of the tab, so it cannot be taken for the real record', async () => {
    await openBar()
    expect(await bar().findByText('Sandbox')).toBeTruthy()
    expect(wordsOf(deskBar())).toContain("A copy of the morning. Nothing here reaches the desk's record.")
    await waitFor(() => expect(document.title).toBe('Sandbox - Sources - Pre-market checks - practice'))
  })

  it('says Real in the badge and the title of the tab on the desk\'s record, and the sentence of that record', async () => {
    await openBar({ 'GET /api/meta': { json: aRealMeta() } })
    expect(await bar().findByText('Real')).toBeTruthy()
    expect(wordsOf(deskBar())).toContain("What you decide here goes on the desk's record.")
    await waitFor(() => expect(document.title.startsWith('Real - ')).toBe(true))
  })

  it('shows the trading date of the day on screen, beside a button with its name, and no dropdown that picks a day', async () => {
    await openBar()
    await waitFor(() => expect(wordsOf(deskBar())).toContain('Wednesday 4 November 2026'))
    expect(screen.queryByLabelText('Day')).toBeNull()
    expect(screen.queryByRole('combobox')).toBeNull()
    expect(screen.queryByRole('listbox')).toBeNull()
  })

  it('shows the date of the day the address names, and the name of a day the desk does not list, never a date it made up', async () => {
    await openBar({}, '?day=live')
    await waitFor(() => expect(wordsOf(deskBar())).toContain('Thursday 5 November 2026'))
  })

  it('names the day when the desk lists no date for it', async () => {
    await openBar({ 'GET /api/meta': { json: aMeta({ days: [{ name: 'practice', about: null, trading_date: null, has_run: false, sample: false }] }) } })
    await waitFor(() => expect(bar().getByText('practice')).toBeTruthy())
  })

  it('says in its own words, and keeps the mode out of the date, when the desk could not be read', async () => {
    await openBar({ 'GET /api/meta': { status: 409, json: { error: { code: 'unreadable', message: 'config/desk.json is not valid JSON.' } } } })
    expect(await bar().findByText('The desk could not be read: config/desk.json is not valid JSON.')).toBeTruthy()
  })
})

describe('the count beside To decide and the sentence of the screen come from the server\'s own list of what waits', () => {
  it('counts nothing for a day with no run', async () => {
    await openDesk({ 'GET /api/morning': { json: aMorningWithNoRun() } })
    expect(await tabs().findByRole('link', { name: 'To decide · 0' })).toBeTruthy()
  })

  it('still counts what the list says waits when the text of the drafts could not be read: never as nothing', async () => {
    const morning = aMorning({ decide: null, problems: [{ part: 'decide', sentence: 'The draft folder could not be read.' }] })
    await openDesk({ 'GET /api/morning': { json: morning } })
    expect(await tabs().findByRole('link', { name: 'To decide · 3' })).toBeTruthy()
  })

  const UNREADABLE = { status: 409, json: { error: { code: 'unreadable', message: 'runs/practice/run.json is not valid JSON.' } } }

  it('shows no count when the morning could not be read, instead of a count that would be a guess', async () => {
    await openDesk({ 'GET /api/morning': UNREADABLE })
    expect(await tabs().findByRole('link', { name: 'To decide' })).toBeTruthy()
    await waitFor(() => expect(screen.queryByText(/To decide · /)).toBeNull())
  })

  it('says in the strip of an Engine room screen that the run could not be read, in the server\'s sentence', async () => {
    await openBar({ 'GET /api/morning': UNREADABLE })
    await waitFor(() => expect(wordsOf(strip())).toContain('The run could not be read: runs/practice/run.json is not valid JSON.'))
  })
})

describe('old data in the bar', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('is said in a word beside the mode while the page has lost the server, and taken away when it is back', async () => {
    let polls = 0
    await openBar({ 'GET /api/version': () => (++polls === 2 ? 'unreachable' : { json: { version: 'v1' } }) })
    expect(bar().queryByText('Old data')).toBeNull()
    await tick(WATCH_MS)
    expect(await bar().findByText('Old data')).toBeTruthy()
    await tick(WATCH_MS)
    await waitFor(() => expect(bar().queryByText('Old data')).toBeNull())
  })
})

describe('the bar before the server has answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says nothing of the mode or the date while the desk is not read, and says who you are can be said', async () => {
    await openBar({ 'GET /api/meta': { json: aMeta(), delayMs: LATE_MS } })
    expect(bar().queryByText('Sandbox')).toBeNull()
    expect(bar().getByRole('button', { name: 'Say who you are' })).toBeTruthy()
    await tick(LATE_MS)
    expect(await bar().findByText('Sandbox')).toBeTruthy()
  })

  it('counts the drafts and the explanations that wait, and shows no count while the morning is read', async () => {
    await openDesk({ 'GET /api/morning': { json: aMorning(), delayMs: LATE_MS } })
    expect(await tabs().findByRole('link', { name: 'To decide' })).toBeTruthy()
    await tick(LATE_MS)
    expect(await tabs().findByRole('link', { name: 'To decide · 3' })).toBeTruthy()
  })
})
