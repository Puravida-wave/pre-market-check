import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { useLayoutEffect } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { deskBar } from '../../test/bar'
import { openApp } from '../../test/open'
import { STUB_SCREENS } from '../../test/screens'
import { SCREENS, type Screen } from '../screens'

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })
const bar = deskBar

describe('the bar', () => {
  it('names the product in a paragraph, because every screen holds the page\'s one heading', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    expect(within(bar()).getByText('Pre-market checks').tagName).toBe('P')
    expect(within(bar()).queryAllByRole('heading')).toHaveLength(0)
  })

  it.each([['/run', 'Run', 'engine'], ['/today', 'Today', 'desk']] as const)(
    'has one link for each screen of the room on screen (%s), in the order of the route table, and marks the one on screen',
    async (hash, title, room) => {
      openApp({ hash, screens: STUB_SCREENS })
      await heading(title)
      const tabs = within(screen.getByRole('navigation', { name: 'Screens' })).getAllByRole('link')
      const ofTheRoom = SCREENS.filter((one) => one.room === room)
      // To decide carries the count of what waits once the morning is read: the words of the tab are what comes before it.
      expect(tabs.map((tab) => (tab.textContent ?? '').replace(/ · \d+$/, ''))).toEqual(ofTheRoom.map((one) => one.label))
      expect(tabs.map((tab) => tab.getAttribute('href'))).toEqual(ofTheRoom.map((one) => `#/${one.id}`))
      expect(tabs.filter((tab) => tab.getAttribute('aria-current') === 'page').map((tab) => tab.textContent)).toEqual([title])
    },
  )

  it('keeps the tab of a screen marked when the address has a second part', async () => {
    openApp({ hash: '/run/trigger', screens: STUB_SCREENS })
    await heading('Run')
    expect(screen.getByRole('link', { name: 'Run' }).getAttribute('aria-current')).toBe('page')
  })

  it('fetches the code of a screen when a tab gets the pointer or the keyboard', async () => {
    const load = vi.fn(() => Promise.resolve({ Component: () => <h1>To decide</h1> }))
    const watched: Screen[] = STUB_SCREENS.map((one) => (one.id === 'to-decide' ? { ...one, load } : one))
    openApp({ screens: watched })
    await heading('Today')
    fireEvent.pointerEnter(screen.getByRole('link', { name: /^To decide/ }))
    expect(load).toHaveBeenCalledTimes(1)
    fireEvent.focus(screen.getByRole('link', { name: /^To decide/ }))
    expect(load).toHaveBeenCalledTimes(2)
  })
})

describe('the day', () => {
  it('is the one the address names: the page watches the version of that day', async () => {
    const { server } = openApp({ search: '?day=best_case', screens: STUB_SCREENS })
    await heading('Today')
    expect(server.asked()).toContain('GET /api/version?day=best_case')
  })

  it('is the day the desk opened on when the address names none', async () => {
    const { server } = openApp({ screens: STUB_SCREENS })
    await heading('Today')
    expect(server.asked()).toContain('GET /api/version')
  })
})

describe('the title of the tab', () => {
  it('names the screen and the product, and follows the screen', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    await waitFor(() => expect(document.title).toBe('Sandbox - Today - Pre-market checks - practice'))
    fireEvent.click(screen.getByRole('link', { name: /^To decide/ }))
    await heading('To decide')
    await waitFor(() => expect(document.title).toBe('Sandbox - To decide - Pre-market checks - practice'))
  })
})

describe('the keyboard', () => {
  it('is left where the browser put it when the page opens', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    expect(document.activeElement).toBe(document.body)
  })

  it('goes to the screen when another is opened, so that its name is read out', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    fireEvent.click(screen.getByRole('link', { name: /^To decide/ }))
    await heading('To decide')
    expect(document.activeElement).toBe(screen.getByRole('main'))
  })

  it('is on the screen from the moment the screen is on the page, not a moment after: nobody types into the page between the two', async () => {
    // The page puts the screen on the document in one commit. A microtask asked for in that commit runs when the commit is done and before anything that
    // React leaves for a later task, so it sees the keyboard as the page left it: on the screen, or still on the body.
    const seen: Array<Element | null> = []
    function Probe() {
      useLayoutEffect(() => queueMicrotask(() => seen.push(document.activeElement)), [])
      return <h1>To decide</h1>
    }
    const probed = STUB_SCREENS.map((one) => (one.id === 'to-decide' ? { ...one, load: () => Promise.resolve({ Component: Probe }) } : one))
    openApp({ screens: probed })
    await heading('Today')
    fireEvent.click(screen.getByRole('link', { name: /^To decide/ }))
    await heading('To decide')
    expect(seen).toEqual([screen.getByRole('main')])
  })

  it('has a first stop that jumps past the bar to the screen', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    fireEvent.click(screen.getByRole('button', { name: 'Skip to the screen' }))
    expect(document.activeElement).toBe(screen.getByRole('main'))
  })
})

describe('the height of the bar', () => {
  const observers: Array<() => void> = []
  let height = 60

  beforeEach(() => {
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback: () => void) {
        observers.push(callback)
      }
      observe() {}
      disconnect() {}
    })
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(() => new DOMRect(0, 0, 100, height))
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    observers.length = 0
    height = 60
  })

  it('is kept in --bar-height, as the bar is now, so that what the page scrolls to is left that much room', async () => {
    openApp({ screens: STUB_SCREENS })
    await heading('Today')
    const root = document.documentElement
    expect(root.style.getPropertyValue('--bar-height')).toBe('60px')
    height = 96
    observers.forEach((measure) => measure())
    expect(root.style.getPropertyValue('--bar-height')).toBe('96px')
  })

  it('is taken away when the page is gone, so that nothing is left behind on the document', async () => {
    const { unmount } = openApp({ screens: STUB_SCREENS })
    await heading('Today')
    unmount()
    expect(document.documentElement.style.getPropertyValue('--bar-height')).toBe('')
  })
})
