import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Today } from '../../../shared/api/types'
import type { RunSlot } from '../../state/live'
import { practiceRun } from '../../test/practiceFixtures'
import { TodayView } from './TodayView'

vi.mock('../../state/live', () => ({ reloadRun: vi.fn(async () => undefined) }))
afterEach(() => cleanup())

const today = (waiting: number): Today => ({ waiting, drafts: [], to_confirm: [], next_run: null })
const slot = (patch = {}): RunSlot => ({ status: 'ready', data: practiceRun(patch), error: null })
const draft = { name: 'Broker.md', owner: 'Broker', text: 'Dear Broker', sha256: 's', blocked: [], decision: null }

describe('the daily view', () => {
  it('counts what waits for a person in words', () => {
    for (const [n, words] of [[0, 'Nothing is waiting for you'], [1, 'One thing is waiting for you'], [3, '3 things are waiting for you']] as const) {
      const view = render(<TodayView day="practice" slot={slot()} today={today(n)} schedule={null} agent={null} />)
      expect(screen.getByRole('heading', { level: 3, name: words })).toBeTruthy()
      view.unmount()
    }
  })

  it('says only Waiting for you until the server has said how many', () => {
    render(<TodayView day="practice" slot={slot()} today={null} schedule={null} agent={null} />)
    expect(screen.getByRole('heading', { level: 3, name: 'Waiting for you' })).toBeTruthy()
  })

  it('offers the drafts to decide, with the buttons that decide them, when the system has run', () => {
    render(<TodayView day="practice" slot={slot({ drafts: [draft] })} today={today(1)} schedule={null} agent={null} />)
    expect(screen.getByRole('button', { name: 'Approve' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Reject' })).toBeTruthy()
  })

  it('says there is nothing to decide yet, and points to the system, before the run', () => {
    render(<TodayView day="practice" slot={null} today={today(0)} schedule={null} agent={null} />)
    expect(screen.getByText('Nothing to decide yet')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'the system' }).getAttribute('href')).toBe('#/system')
  })

  it('says plainly that the last agent run failed, with its last line and the fix', () => {
    const failed = { running: false, scenario: 'practice', started_at: null, exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' }
    render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={null} agent={failed} />)
    const notice = within(screen.getByRole('alert', { name: 'The last run of the agents failed' }))
    expect(notice.getByText('The agents could not start')).toBeTruthy()
    expect(notice.getByText('Not logged in · Please run /login')).toBeTruthy()
    expect(notice.getByText(/Claude Code isn't signed in on this machine\. In a terminal, run `claude`, type \/login, then press Start again\./)).toBeTruthy()
    cleanup()
    render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={null} agent={{ ...failed, exit_code: 0 }} />)
    expect(screen.queryByRole('alert', { name: 'The last run of the agents failed' })).toBeNull()
  })

  it('leads each draft card with who it goes to, and keeps the file and the fingerprint for the expanded text', () => {
    const ati = { ...draft, name: 'ATI.md', owner: 'ATI', sha256: 'abcdef1234567890' }
    render(<TodayView day="practice" slot={slot({ drafts: [ati] })} today={today(1)} schedule={null} agent={null} />)
    expect(screen.getByText('To ATI')).toBeTruthy()
    expect(screen.queryByText('ATI.md')).toBeNull()
    expect(screen.queryByText(/fingerprint/)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Read the text' }))
    expect(screen.getByText(/fingerprint/).textContent).toBe('File ATI.md · fingerprint abcdef123456')
    expect(screen.getByRole('region', { name: 'Text of the draft to ATI' })).toBeTruthy()
  })

  it('shows each market with where it is in its day, from the run', () => {
    render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={null} agent={null} />)
    const strip = within(screen.getByRole('region', { name: 'The markets' }))
    expect(strip.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'LondonBefore its openopens at 08:00, in 15 min', 'XetraBefore its openopens at 08:00, in 15 min', 'New YorkNot yet dueopens at 14:30, in 405 min', 'TokyoClosedtraded 00:00 to 06:30, closed',
    ])
  })

  it('says the markets are not read before a run', () => {
    render(<TodayView day="practice" slot={null} today={today(0)} schedule={null} agent={null} />)
    expect(screen.getByText('No run yet, so the markets are not read.')).toBeTruthy()
  })

  it('shows the last run with the time of day it judged the markets at, and the next run from the server before the schedule', () => {
    const next = { job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }
    render(<TodayView day="practice" slot={slot()} today={{ ...today(0), next_run: next }} schedule={null} agent={null} />)
    const strip = within(screen.getByRole('region', { name: 'The last run and the next' }))
    expect(strip.getByText(/^The checks/).textContent).toBe('The checks, every market judged at 07:45.')
    expect(screen.getByRole('region', { name: 'The last run and the next' }).textContent).not.toMatch(/Started|\d{4}-\d{2}-\d{2}T/)
    expect(strip.getByText('Tue 1 Dec 07:00 UTC')).toBeTruthy()
    cleanup()
    render(<TodayView day="practice" slot={null} today={today(0)} schedule={null} agent={null} />)
    expect(screen.getByText('Nothing has run yet.')).toBeTruthy()
    expect(screen.getByText('No schedule yet.')).toBeTruthy()
  })

  it('lists the next runs, and says there is no schedule when there are none', () => {
    const runs = { jobs: [], is_example: false, next: [{ job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }, { job: 'New York', at: '2026-12-01T13:30:00Z' }] }
    const view = render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={runs} agent={null} />)
    expect(within(screen.getByRole('region', { name: 'The next runs' })).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['London Tue 1 Dec 07:00 UTC', 'New York 13:30'])
    view.unmount()
    render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={null} agent={null} />)
    expect(screen.getByText('No schedule yet. Set when it runs in chapter 8.')).toBeTruthy()
    cleanup()
    render(<TodayView day="practice" slot={slot()} today={today(0)} schedule={{ ...runs, is_example: true }} agent={null} />)
    expect(screen.getByText('No schedule yet. Set when it runs in chapter 8.')).toBeTruthy()
  })
})
