import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { ActivityEvent } from '../../../../shared/api/types'
import { activityStore } from '../../../state/live'
import { real } from '../../../test/real'
import { ActivityFeed } from './ActivityFeed'

const ev = (seq: number, patch: Partial<ActivityEvent> = {}): ActivityEvent => ({
  seq, ts: `2026-11-16T18:0${seq % 10}:00Z`, source: 'hook', actor: 'agent', kind: 'read', text: `read file ${seq}`, detail: null, blocked: false, scenario: 'practice', ...patch,
})

const LONG_REASON = 'Blocked by the guard hook: only the engine commands may run. Allowed commands are python3 -m premarket run, cite, recheck and score. Everything else is refused, whatever the prompt says.'

const put = (events: ActivityEvent[]) => act(() => activityStore.set({ events, status: 'ready', error: null }))

beforeEach(() => {
  Element.prototype.scrollIntoView = () => undefined
})
afterEach(() => cleanup())

describe('the activity feed', () => {
  it('counts what it shows, including two rows for the same call', () => {
    // The server may send one call twice. The feed renders what arrives and counts what it renders.
    put([ev(1), ev(2, { source: 'agent', text: 'read file 1' }), ev(3, { kind: 'blocked', blocked: true, text: 'ls runs/practice/', detail: LONG_REASON })])
    const { container } = render(<ActivityFeed />)
    expect(container.querySelectorAll('.feed-row')).toHaveLength(3)
    expect(container.querySelector('.feed-status')!.textContent).toContain('3 events · 1 blocked')
  })

  it('counts only the blocked rows when it is told to show only those', () => {
    put([ev(1), ev(2), ev(3, { kind: 'blocked', blocked: true, text: 'a' }), ev(4, { kind: 'blocked', blocked: true, text: 'b' })])
    const { container, getByText } = render(<ActivityFeed />)
    fireEvent.click(getByText('Show blocked only'))
    expect(container.querySelectorAll('.feed-row')).toHaveLength(2)
    expect(container.querySelector('.feed-status')!.textContent).toContain('2 events · 2 blocked')
  })

  it('shows the first sentence of a blocked reason and opens to the rest', () => {
    put([ev(1, { kind: 'blocked', blocked: true, text: 'tried to run ls runs/practice/', detail: LONG_REASON })])
    const { container, getByText } = render(<ActivityFeed />)
    const detail = () => container.querySelector('.feed-detail')!.textContent
    expect(detail()).toBe('Blocked by the guard hook: only the engine commands may run.')
    expect(container.querySelector('.feed-blocked')!.textContent).toBe('Blocked')
    fireEvent.click(getByText('Show the whole reason'))
    expect(detail()).toContain('Everything else is refused')
    fireEvent.click(getByText('Show less'))
    expect(detail()).toBe('Blocked by the guard hook: only the engine commands may run.')
  })

  it('has no expand control on a short row', () => {
    put([ev(1)])
    const { container } = render(<ActivityFeed />)
    expect(container.querySelector('.feed-expand')).toBeNull()
  })

  it('writes times in UTC with a Z', () => {
    put([ev(1, { ts: '2026-11-16T18:03:05Z' })])
    const { container } = render(<ActivityFeed />)
    expect(container.querySelector('.feed-t')!.textContent).toBe('18:03:05Z')
  })

  // The stop check's lines are the hook's own, as the real server sent them: it held a run three times, let it go with things unfinished, and let one end.
  const stopLines = real.activity.events.filter((e) => e.actor === 'stop check')

  it('reads a hold of the stop check as a sentence with the check as its actor, and keeps the whole reason behind the button', () => {
    const held = stopLines.find((e) => e.kind === 'blocked')!
    put([held])
    const { container, getByText } = render(<ActivityFeed />)
    expect(container.querySelector('.feed-who')!.textContent).toBe('Stop check')
    expect(container.querySelector('.feed-body-text')!.textContent).toBe(held.text)
    expect(container.querySelector('.feed-body-text')!.textContent).toMatch(/^held the run: /)
    // Not a call the guard blocked: no Blocked label, and the reason is not said twice.
    expect(container.querySelector('.feed-blocked')).toBeNull()
    expect(container.querySelector('.feed-detail')).toBeNull()
    fireEvent.click(getByText('Show the whole reason'))
    expect(container.querySelector('.feed-detail')!.textContent).toBe(held.detail)
  })

  it('counts the holds apart from the calls the guard blocked, and does not offer them as blocked calls', () => {
    const refused = real.activity.events.filter((e) => e.source === 'hook' && e.kind === 'blocked' && e.actor !== 'stop check')
    put([...stopLines, ...refused])
    const { container, getByText } = render(<ActivityFeed />)
    expect(container.querySelector('.feed-status')!.textContent).toContain(`${stopLines.length + refused.length} events · ${refused.length} blocked · 3 held`)
    fireEvent.click(getByText('Show blocked only'))
    expect(container.querySelectorAll('.feed-row')).toHaveLength(refused.length)
    expect([...container.querySelectorAll('.feed-who')].some((n) => n.textContent === 'Stop check')).toBe(false)
  })

  it('says the stop check let the run end, or let it end with things unfinished for a person to read, in the sentence the server gave, once', () => {
    const ended = stopLines.filter((e) => e.kind === 'finish')
    expect(ended.map((e) => e.text)).toEqual(['let the run end with 1 things unfinished after 3 holds: a person must read them', 'let the run end'])
    put(ended)
    const { container } = render(<ActivityFeed />)
    const rows = [...container.querySelectorAll('.feed-row')]
    expect(rows.map((r) => r.querySelector('.feed-who')!.textContent)).toEqual(['Stop check', 'Stop check'])
    expect(rows.every((r) => r.getAttribute('data-blocked') === null)).toBe(true)
    // The unfinished line carries the same sentence as its detail: it is said once. The one that let the run end says what it checked.
    expect(rows[0]!.querySelector('.feed-detail')).toBeNull()
    expect(rows[1]!.querySelector('.feed-detail')!.textContent).toMatch(/^findings checked for practice: every finding has an outcome and a source/)
  })

  it('shows the guard\'s new sentences as the reason of a blocked call, the first sentence at a glance', () => {
    const refused = real.activity.events.filter((e) => e.source === 'hook' && e.kind === 'blocked' && e.actor !== 'stop check')
    expect(refused.map((e) => e.text)).toEqual(['was blocked from reading /etc/hosts', 'was blocked from searching the project', 'was blocked from using the WebFetch tool', 'was blocked from handing work to stranger'])
    put(refused)
    const { container } = render(<ActivityFeed />)
    const details = [...container.querySelectorAll('.feed-detail')].map((n) => n.textContent)
    expect(details[0]).toMatch(/^The agent reads inside this project only, and '.+' is outside it\.$/)
    // A long first sentence is cut at a word, and the button opens the whole of it.
    expect(details[3]).toMatch(/^Only the four named helpers may be started \(forecasts-alphas, .+…$/)
    fireEvent.click(container.querySelectorAll('.feed-expand')[3]!)
    expect(container.querySelectorAll('.feed-detail')[3]!.textContent).toMatch(/is not one of them\. Start one of them by name\.$/)
  })

  it('says what will appear when there is nothing yet', () => {
    put([])
    const { container } = render(<ActivityFeed />)
    expect(container.querySelector('.feed-empty')!.textContent).toContain('Run Claude Code in the panel below')
  })
})
