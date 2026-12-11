import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { useParams } from 'react-router'
import { fireEvent } from '@testing-library/react'
import { goTo, openApp } from '../test/open'
import { STUB_SCREENS } from '../test/screens'
import { SCREENS, type Screen } from './screens'

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })

describe('the hash routes', () => {
  it('are the three desk tabs and the five of the Engine room, in the order of the bar', () => {
    expect(SCREENS.map((one) => `#/${one.id}`)).toEqual([
      '#/today', '#/to-decide', '#/record', '#/run', '#/logs', '#/sources', '#/evals', '#/settings',
    ])
    expect(SCREENS.map((one) => one.label)).toEqual(['Today', 'To decide', 'Record', 'Run', 'Logs', 'Sources', 'Evals', 'Settings'])
    expect(SCREENS.map((one) => one.room)).toEqual(['desk', 'desk', 'desk', 'engine', 'engine', 'engine', 'engine', 'engine'])
  })

  it.each(SCREENS.map((one) => [one.label, one.id] as const))('shows %s at #/%s', async (label, id) => {
    openApp({ hash: `/${id}`, screens: STUB_SCREENS })
    expect(await heading(label)).toBeTruthy()
    expect(window.location.hash).toBe(`#/${id}`)
  })

  it('moves to the screen of a tab when the tab is pressed, and the address says so', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    fireEvent.click(screen.getByRole('link', { name: /^To decide/ }))
    expect(await heading('To decide')).toBeTruthy()
    expect(window.location.hash).toBe('#/to-decide')
  })

  it('follows the address when it changes without a press, as a bookmark or the back button does', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    await goTo('#/logs')
    expect(await heading('Logs')).toBeTruthy()
  })
})

describe('an address the desk had before it had a Today, a To decide and a Record', () => {
  it.each([
    ['/board', 'Today', '#/today'],
    ['/approvals', 'To decide', '#/to-decide'],
    ['/decisions', 'Record', '#/record'],
    ['/board/a/b/c', 'Today', '#/today'],
    ['/approvals/some-draft', 'To decide', '#/to-decide'],
    ['/decisions/x/y', 'Record', '#/record'],
  ])('leads %s to the %s screen, in place of the old address', async (hash, title, now) => {
    const before = window.history.length
    openApp({ hash, screens: STUB_SCREENS })
    expect(await heading(title)).toBeTruthy()
    expect(window.location.hash).toBe(now)
    expect(window.history.length).toBe(before)
  })

  it('keeps the day the page was asked for, which stands before the #', async () => {
    openApp({ hash: '/approvals', search: '?day=best_case', screens: STUB_SCREENS })
    await heading('To decide')
    expect(window.location.search).toBe('?day=best_case')
  })
})

describe('an address that names no screen', () => {
  it.each(['/markets', '/', '/nothing/here', '/today/a/b/c'])('opens Today, in place of %s', async (hash) => {
    const before = window.history.length
    openApp({ hash, screens: STUB_SCREENS })
    expect(await heading('Today')).toBeTruthy()
    expect(window.location.hash).toBe('#/today')
    expect(window.history.length).toBe(before)
  })

  it('opens Today when the page has no address after its own', async () => {
    openApp({ hash: '', screens: STUB_SCREENS })
    expect(await heading('Today')).toBeTruthy()
    expect(window.location.hash).toBe('#/today')
  })

  it('keeps what stands before the #, such as the day the page was asked for', async () => {
    openApp({ hash: '/markets', search: '?day=best_case', screens: STUB_SCREENS })
    await heading('Today')
    expect(window.location.search).toBe('?day=best_case')
  })
})

describe('the second part of an address', () => {
  it('belongs to its screen: #/run/trigger is the Run screen, with `trigger` to read', async () => {
    const seen = vi.fn()
    const listening: Screen[] = SCREENS.map((one) => ({
      ...one,
      load: () => Promise.resolve({
        Component: function Probe() {
          seen(one.id, useParams().sub)
          return <h1>{one.label}</h1>
        },
      }),
    }))
    openApp({ hash: '/run/trigger', screens: listening })
    await heading('Run')
    expect(seen).toHaveBeenCalledWith('run', 'trigger')
  })

  it('may have a third: #/run/agents/premarket-run is the Run screen, its part `agents` and the name of the agent in it, as the name was written', async () => {
    const seen = vi.fn()
    const listening: Screen[] = SCREENS.map((one) => ({
      ...one,
      load: () => Promise.resolve({
        Component: function Probe() {
          const { sub, part } = useParams()
          seen(one.id, sub, part)
          return <h1>{one.label}</h1>
        },
      }),
    }))
    openApp({ hash: '/run/agents/a%20b', screens: listening })
    await heading('Run')
    expect(seen).toHaveBeenCalledWith('run', 'agents', 'a b')
  })
})

describe('the code of a screen', () => {
  it('is fetched when the screen is opened, and not before', async () => {
    const loads = SCREENS.map((one) => vi.fn(() => Promise.resolve({ Component: () => <h1>{one.label}</h1> })))
    const counted: Screen[] = SCREENS.map((one, at) => ({ ...one, load: loads[at] ?? one.load }))
    openApp({ hash: '/today', screens: counted })
    await heading('Today')
    expect(loads.map((load) => load.mock.calls.length)).toEqual([1, 0, 0, 0, 0, 0, 0, 0])
    await goTo('#/logs')
    await heading('Logs')
    expect(loads.map((load) => load.mock.calls.length)).toEqual([1, 0, 0, 0, 1, 0, 0, 0])
  })
})
