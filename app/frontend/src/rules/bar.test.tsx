import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SCREENS } from '../app/screens'
import { openApp } from '../test/open'
import { OPENS_SOMETHING } from './simple.count'
import { MOST } from './simple.limits'

/** The words of a tab without the count that may follow: "To decide · 2" is "To decide". */
const withoutCount = (text: string | null): string => (text ?? '').replace(/\s*·\s*\d+$/, '').trim()

const labelsOf = (room: 'desk' | 'engine'): string[] => SCREENS.filter((entry) => entry.room === room).map((entry) => entry.label)

describe('the bar is the desk tabs or the Engine room tabs of the route table, and nothing that opens a menu', () => {
  it('has three screens of the desk and five of the Engine room in the table', () => {
    expect(labelsOf('desk')).toHaveLength(MOST.deskTabs)
    expect(labelsOf('engine')).toHaveLength(MOST.engineTabs)
    expect(SCREENS).toHaveLength(MOST.deskTabs + MOST.engineTabs)
  })

  it('shows every screen of the desk as a tab, in the order of the table, and marks the one on screen', async () => {
    openApp({ hash: '/today' })
    const tabs = within(await screen.findByRole('navigation', { name: 'Screens' })).getAllByRole('link')
    expect(tabs.map((tab) => withoutCount(tab.textContent))).toEqual(labelsOf('desk'))
    expect(tabs.filter((tab) => tab.getAttribute('aria-current') === 'page').map((tab) => tab.textContent)).toEqual(['Today'])
  })

  it('shows every screen of the Engine room as a tab, in the order of the table, when Engine room is pressed', async () => {
    openApp({ hash: '/today' })
    await screen.findByRole('navigation', { name: 'Screens' })
    fireEvent.click(screen.getByRole('button', { name: 'Engine room' }))
    await screen.findByRole('heading', { level: 1, name: 'Run' })
    const tabs = within(screen.getByRole('navigation', { name: 'Screens' })).getAllByRole('link')
    expect(tabs.map((tab) => withoutCount(tab.textContent))).toEqual(labelsOf('engine'))
    expect(tabs.filter((tab) => tab.getAttribute('aria-current') === 'page').map((tab) => tab.textContent)).toEqual(['Run'])
  })

  it('has nothing that opens a menu, a list to pick from or a fold, in the bar or on the screen', async () => {
    openApp({ hash: '/today' })
    await screen.findByRole('navigation', { name: 'Screens' })
    expect(document.querySelectorAll(OPENS_SOMETHING)).toHaveLength(0)
  })
})
