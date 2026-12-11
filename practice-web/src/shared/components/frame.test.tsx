import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { EvidencePanelSample } from './EvidencePanel.sample'
import { EvidencePartSample } from './EvidencePart.sample'
import { LogLinesSample } from './LogLines.sample'
import { RailSample } from './Rail.sample'
import { StepCheckSample } from './StepCheck.sample'
import { ThemeToggleSample } from './ThemeToggle.sample'
import { TopBarSample } from './TopBar.sample'

afterEach(() => {
  cleanup()
  document.documentElement.removeAttribute('data-theme')
})

describe('the frame both apps are built from: the bar, the list down the left and the panel on the right', () => {
  it('the bar names the app without making it a heading, says what the page is on, and reads its pill out with what it is', () => {
    render(<TopBarSample />)
    const bar = within(screen.getByRole('banner'))
    expect(bar.queryByRole('heading')).toBeNull()
    expect(bar.getByText('Pre-market desk')).toBeTruthy()
    expect(bar.getByRole('status').getAttribute('aria-label')).toBe('Markets judged at: 07:45 UTC')
    expect(bar.getByRole('link', { name: 'Run' })).toBeTruthy()
  })

  it('the list is numbered under its headings; the entry the page shows is current, and the one to look at next is marked', () => {
    render(<RailSample />)
    const list = within(screen.getByRole('navigation', { name: 'The steps' }))
    expect(list.getByText('Code calculates')).toBeTruthy()
    const links = list.getAllByRole('link')
    expect(links.map((link) => link.textContent)).toEqual(['1Start the runDone', '2Find the open marketsWorking'])
    expect(links.map((link) => link.getAttribute('aria-current'))).toEqual([null, 'page'])
    expect(links.map((link) => link.closest('li')?.hasAttribute('data-marked'))).toEqual([false, true])
  })

  it('the theme switch says what it switches to, switches the page, and keeps nothing in the browser', () => {
    render(<ThemeToggleSample />)
    fireEvent.click(screen.getByRole('button', { name: 'Switch to the dark theme' }))
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    expect(screen.getByRole('button', { name: 'Switch to the light theme' })).toBeTruthy()
    expect(window.localStorage.length).toBe(0)
  })

  it('the log lines carry their time and who, and a stopped line says so in a word', () => {
    render(<LogLinesSample />)
    const lines = within(screen.getByRole('list', { name: 'The last 2 lines, 1 stopped' })).getAllByRole('listitem')
    expect(lines.map((line) => line.textContent)).toEqual(['07:46:10 agent ran approvestopped', '07:45:02 code ran the checks'])
    expect(lines.map((line) => line.hasAttribute('data-blocked'))).toEqual([true, false])
  })

  it('the panel is one region of documents and logs, and each part has its small heading', () => {
    render(<><EvidencePanelSample /><EvidencePartSample /></>)
    expect(within(screen.getByRole('region', { name: 'Documents and logs' })).getByRole('heading', { name: 'Documents · Logs' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Documents' })).toBeTruthy()
  })

  it('the check made on a step says whether it held, then what was checked and the detail as the server wrote them', () => {
    render(<StepCheckSample />)
    expect(screen.getByText(/every file was read/).textContent).toBe('Not in order: every file was read. positions_epsilon.csv has no rows.')
  })
})
