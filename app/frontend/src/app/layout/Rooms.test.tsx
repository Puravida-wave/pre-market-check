import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { deskBar, findDeskBar } from '../../test/bar'
import { aMorning } from '../../test/morning'
import { openApp } from '../../test/open'
import { aProcessList, aRunningProcess } from '../../test/processes'
import { STUB_SCREENS } from '../../test/screens'
import { OPENS_SOMETHING } from '../../rules/simple.count'

const heading = (name: string) => screen.findByRole('heading', { level: 1, name })
const tabs = () => within(screen.getByRole('navigation', { name: 'Screens' }))
const labelsOfTabs = () => tabs().getAllByRole('link').map((tab) => (tab.textContent ?? '').replace(/ · \d+$/, ''))
const bar = () => within(deskBar())

describe('the desk tabs and the Engine room: two rows of plain tabs and buttons, and no menu', () => {
  it('shows three desk tabs on a desk screen, Today, To decide with its count and Record, and marks the one on screen', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    expect(labelsOfTabs()).toEqual(['Today', 'To decide', 'Record'])
    expect(tabs().getAllByRole('link').map((tab) => tab.getAttribute('href'))).toEqual(['#/today', '#/to-decide', '#/record'])
    expect(tabs().getByRole('link', { name: 'Today' }).getAttribute('aria-current')).toBe('page')
    expect(await tabs().findByRole('link', { name: 'To decide · 3' })).toBeTruthy()
  })

  it('shows the builders\' five tabs on an Engine room screen, in their order, and a Desk button back', async () => {
    openApp({ hash: '/run', screens: STUB_SCREENS })
    await heading('Run')
    expect(labelsOfTabs()).toEqual(['Run', 'Logs', 'Sources', 'Evals', 'Settings'])
    expect(tabs().getAllByRole('link').map((tab) => tab.getAttribute('href'))).toEqual(['#/run', '#/logs', '#/sources', '#/evals', '#/settings'])
    expect(tabs().getByRole('link', { name: 'Run' }).getAttribute('aria-current')).toBe('page')
    expect(bar().getByRole('button', { name: 'Desk' })).toBeTruthy()
    expect(bar().queryByRole('button', { name: 'Engine room' })).toBeNull()
  })

  it.each([['/to-decide', 'To decide'], ['/record', 'Record']])('keeps the desk row on %s, with the one button to the Engine room', async (hash, title) => {
    openApp({ hash, screens: STUB_SCREENS })
    await heading(title)
    expect(labelsOfTabs()).toEqual(['Today', 'To decide', 'Record'])
    expect(bar().getByRole('button', { name: 'Engine room' })).toBeTruthy()
    expect(bar().queryByRole('button', { name: 'Desk' })).toBeNull()
  })

  it('switches the row when Engine room is pressed, and the address says where you are', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    fireEvent.click(bar().getByRole('button', { name: 'Engine room' }))
    await heading('Run')
    expect(window.location.hash).toBe('#/run')
    expect(labelsOfTabs()).toEqual(['Run', 'Logs', 'Sources', 'Evals', 'Settings'])
  })

  it('switches back to the desk when Desk is pressed, on Today', async () => {
    openApp({ hash: '/evals', screens: STUB_SCREENS })
    await heading('Evals')
    fireEvent.click(bar().getByRole('button', { name: 'Desk' }))
    await heading('Today')
    expect(window.location.hash).toBe('#/today')
    expect(labelsOfTabs()).toEqual(['Today', 'To decide', 'Record'])
  })

  it('opens nothing: no menu, no dropdown, no fold in either row', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS })
    await heading('Today')
    expect(deskBar().querySelectorAll(OPENS_SOMETHING)).toHaveLength(0)
    fireEvent.click(bar().getByRole('button', { name: 'Engine room' }))
    await heading('Run')
    expect(deskBar().querySelectorAll(OPENS_SOMETHING)).toHaveLength(0)
  })

  it.each(['/today', '/run'])('keeps the sandbox badge, the day button and the who-you-are button in the bar on %s', async (hash) => {
    openApp({ hash, screens: STUB_SCREENS })
    await waitFor(() => expect(bar().getByText('Sandbox')).toBeTruthy())
    expect(bar().getByRole('button', { name: 'Say who you are' })).toBeTruthy()
    await waitFor(() => expect(deskBar().textContent).toContain('Wednesday 4 November 2026'))
  })
})

describe('the strip under the bar, and the Processes button', () => {
  const running = aProcessList([aRunningProcess({ id: 'p2', kind: 'agents' }), aRunningProcess({ id: 'p3', kind: 'scheduler' })])

  it('shows the run strip on an Engine room screen: the run, Run steps, Processes and the Terminal', async () => {
    openApp({ hash: '/run', screens: STUB_SCREENS })
    await heading('Run')
    const strip = within(screen.getByRole('group', { name: 'Where the run stands' }))
    expect(strip.getByRole('button', { name: 'Run steps' })).toBeTruthy()
    expect(strip.getByRole('button', { name: /^Processes/ })).toBeTruthy()
    expect(strip.getByRole('button', { name: /Terminal/ })).toBeTruthy()
    await waitFor(() => expect(strip.getByText('Run practice-20261201T213652Z')).toBeTruthy())
  })

  it.each(['/today', '/to-decide', '/record'])('shows no run strip, no Run steps and no Terminal on %s', async (hash) => {
    openApp({ hash, screens: STUB_SCREENS })
    await screen.findByRole('heading', { level: 1 })
    expect(screen.queryByRole('group', { name: 'Where the run stands' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Run steps' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Terminal/ })).toBeNull()
  })

  it.each(['/today', '/to-decide', '/record'])('keeps the Processes button reachable on %s, with the count of the processes that run', async (hash) => {
    openApp({ hash, screens: STUB_SCREENS, answers: { 'GET /api/processes': { json: running }, 'GET /api/morning': { json: aMorning() } } })
    await findDeskBar()
    const button = await bar().findByRole('button', { name: 'Processes 2 running' })
    expect(button.textContent).toBe('Processes 2')
    expect(screen.getAllByRole('button', { name: /^Processes/ })).toHaveLength(1)
  })

  it('has one Processes button on an Engine room screen too, not one in the bar and one in the strip', async () => {
    openApp({ hash: '/logs', screens: STUB_SCREENS, answers: { 'GET /api/processes': { json: running } } })
    await screen.findByRole('button', { name: 'Processes 2 running' })
    expect(screen.getAllByRole('button', { name: /^Processes/ })).toHaveLength(1)
  })

  it('opens the Processes panel from the desk, as it does from the strip', async () => {
    openApp({ hash: '/today', screens: STUB_SCREENS, answers: { 'GET /api/processes': { json: running } } })
    await findDeskBar()
    fireEvent.click(await bar().findByRole('button', { name: 'Processes 2 running' }))
    expect(await screen.findByRole('dialog', { name: 'Processes' })).toBeTruthy()
  })
})
