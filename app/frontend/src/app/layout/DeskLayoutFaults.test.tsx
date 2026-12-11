import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { WATCH_MS } from '../../api/polling'
import { deskBar } from '../../test/bar'
import { openApp } from '../../test/open'
import { STUB_SCREENS } from '../../test/screens'
import { tick } from '../../test/time'
import { reloadPage } from '../reload'
import type { Screen } from '../screens'

vi.mock('../reload', () => ({ reloadPage: vi.fn() }))

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })
const bar = deskBar

describe('a screen that breaks', () => {
  const broken = (what: () => Promise<{ Component: () => never }>): Screen[] => STUB_SCREENS.map((one) => (one.id === 'today' ? { ...one, load: what } : one))

  it('leaves the bar, and says in plain words that the page could not go on, with a button to load it again', async () => {
    openApp({
      screens: broken(() => Promise.resolve({ Component: () => { throw new Error('the screen broke') } })),
    })
    expect(await screen.findByText('This page could not go on')).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Screens' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Load the page again' }))
    expect(reloadPage).toHaveBeenCalledTimes(1)
  })

  it('does the same when the code of the screen cannot be fetched because the server was stopped', async () => {
    openApp({ screens: broken(() => Promise.reject(new Error('Failed to fetch dynamically imported module'))) })
    expect(await screen.findByText('This page could not go on')).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Screens' })).toBeTruthy()
  })
})

describe('what the page says of the server', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says nothing while the server answers, and keeps its place for the words that come: a status region, empty', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByRole('status', { name: 'The server' }).textContent).toBe('')
    expect(screen.getByRole('main').hasAttribute('data-old')).toBe(false)
  })

  it('says when it lost the server, marks what it shows as old, and says when the server is back', async () => {
    let answers = 0
    openApp({ screens: STUB_SCREENS, answers: { 'GET /api/version': () => (++answers === 2 ? 'unreachable' : { json: { version: 'v1' } }) } })
    await heading('Today')
    await tick(WATCH_MS)
    expect((await screen.findByRole('alert')).textContent).toMatch(/^This page lost the server at \d\d:\d\d:\d\d\. What you see is from then\.$/)
    expect(screen.getByRole('main').hasAttribute('data-old')).toBe(true)
    expect(bar().hasAttribute('data-old')).toBe(true)
    await tick(WATCH_MS)
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByRole('status', { name: 'The server' }).textContent).toMatch(/^The server is back at \d\d:\d\d:\d\d\. What you see was read again\.$/)
    await tick(10_000)
    expect(screen.getByRole('status', { name: 'The server' }).textContent).toBe('')
    expect(screen.getByRole('main').hasAttribute('data-old')).toBe(false)
  })

  it('gives the server\'s own sentence when it refused to answer, and does not call that a lost server', async () => {
    const sentence = 'That day is not one of this desk\'s days.'
    openApp({ screens: STUB_SCREENS, answers: { 'GET /api/version': { status: 404, json: { error: { code: 'day_not_found', message: sentence } } } } })
    await heading('Today')
    expect((await screen.findByRole('alert')).textContent).toBe(`The server refused to answer: ${sentence}`)
    expect(screen.getByRole('main').hasAttribute('data-old')).toBe(false)
  })
})
