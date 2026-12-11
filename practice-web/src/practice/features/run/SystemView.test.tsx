import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ActivityEvent, AgentRecord } from '../../../shared/api/types'
import type { RunSlot } from '../../state/live'
import { real } from '../../test/real'
import { makeRun, workflow } from '../../test/runState'
import { SystemView } from './SystemView'

const activity = vi.hoisted(() => ({ state: { events: [] as unknown[], status: 'ready', error: null as string | null } }))
vi.mock('../../state/live', () => ({
  reloadRun: vi.fn(async () => undefined),
  loadActivity: vi.fn(async () => undefined),
  useActivity: (selector: (s: typeof activity.state) => unknown) => selector(activity.state),
}))

const event = (seq: number, text: string, blocked = false): ActivityEvent => ({
  seq, ts: `2026-11-23T09:00:0${seq}Z`, source: 'hook', actor: 'agent', kind: blocked ? 'blocked' : 'command', text, detail: blocked ? 'That belongs to a person.' : null, blocked, scenario: 'practice',
})

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) { this.setAttribute('open', '') }
  globalThis.ResizeObserver = class { observe() { /* nothing */ } unobserve() { /* nothing */ } disconnect() { /* nothing */ } } as unknown as typeof ResizeObserver
  activity.state = { events: [event(1, 'ls runs'), event(2, 'approve the draft', true), event(3, 'cat notes')], status: 'ready', error: null }
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const ready = (patch = {}): RunSlot => ({ status: 'ready', data: makeRun(undefined, patch), error: null })
const show = (slot: RunSlot | null = ready(), onReview = () => undefined) =>
  render(<SystemView day="practice" slot={slot} workflow={workflow} fileCount={22} agent={null} onReview={onReview} onOpenFile={() => undefined} />)
const row = (n: number) => document.getElementById(`step-${n}`) as HTMLElement
const log = () => document.querySelector('details.log') as HTMLDetailsElement

describe('the system view', () => {
  it('shows every step the system takes, under the three phases of the workflow', () => {
    show()
    expect(screen.getByRole('heading', { name: /This run/ })).toBeTruthy()
    expect(['Code finds what is wrong', 'The AI explains, code checks the AI', 'People decide, code remembers'].every((name) => screen.getByRole('region', { name }))).toBe(true)
    expect(document.querySelectorAll('.tl-row')).toHaveLength(16)
    expect(screen.getByText(/^Every step the system takes in the morning, in order\./)).toBeTruthy()
    expect(screen.getByText(/people decide before code remembers/)).toBeTruthy()
  })

  it('opens a step on a click and says what is waiting for a person at the top', () => {
    show()
    const head = within(row(4)).getAllByRole('button')[0]!
    expect(head.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(head)
    expect(head.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('region', { name: 'What needs you' }).textContent).toContain('waiting for you')
  })

  it('sends a person to the drafts from the sentence at the top', () => {
    const onReview = vi.fn()
    show(ready(), onReview)
    fireEvent.click(screen.getByRole('button', { name: 'Review the drafts' }))
    expect(onReview).toHaveBeenCalledTimes(1)
  })

  it('draws the canvas at the top of the page when asked, and only then', () => {
    show()
    expect(screen.queryByRole('region', { name: 'The run as a canvas' })).toBeNull()
    cleanup()
    render(<SystemView day="practice" slot={ready()} workflow={workflow} fileCount={22} agent={null} onReview={() => undefined} onOpenFile={() => undefined} inlineCanvas />)
    const canvas = screen.getByRole('region', { name: 'The run as a canvas' })
    expect(canvas.className).toBe('canvas-inline')
    const page = document.querySelector('.stack') as HTMLElement
    expect(Array.from(page.children).indexOf(canvas)).toBeLessThan(Array.from(page.children).indexOf(document.querySelector('.attention') as HTMLElement))
    expect(screen.getByRole('button', { name: 'Open the canvas full screen' })).toBeTruthy()
    expect(document.querySelectorAll('.tl-row')).toHaveLength(16)
  })

  it('opens the step it was sent to from the pipeline strip', () => {
    render(<SystemView day="practice" slot={ready()} workflow={workflow} fileCount={22} agent={null} onReview={() => undefined} onOpenFile={() => undefined} focusStep={8} />)
    expect(within(row(8)).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('true')
    expect(within(row(4)).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('false')
  })

  it('opens a step past the old thirteenth, as the pipeline strip and the address send a person to it', () => {
    render(<SystemView day="practice" slot={ready()} workflow={workflow} fileCount={22} agent={null} onReview={() => undefined} onOpenFile={() => undefined} focusStep={16} />)
    expect(within(row(16)).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('true')
    expect(within(row(13)).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('true')   // the approval waits, so it is open by itself
    expect(within(row(15)).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('false')
  })

  it('opens the canvas from its own button', () => {
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Open the canvas' }))
    expect(screen.getByRole('dialog', { name: 'The run as a canvas', hidden: true })).toBeTruthy()
  })

  it('lists the earlier runs of the day under the steps, when there are any', () => {
    show(ready({ history: [{ run_id: 'r0', started_at: '2026-11-22T07:00:00Z', phase: 'auto' }] }))
    expect(screen.getByRole('heading', { name: 'Earlier runs of this day' })).toBeTruthy()
    cleanup()
    show()
    expect(screen.queryByRole('heading', { name: 'Earlier runs of this day' })).toBeNull()
  })

  it('counts the blocked calls on the log line, with the log closed', () => {
    show()
    expect(within(log()).getByText('1 blocked')).toBeTruthy()
    expect(log().open).toBe(false)
  })

  it('shows a loading state, and an error that can be tried again', () => {
    show({ status: 'loading', data: null, error: null })
    expect(screen.getByLabelText('Loading')).toBeTruthy()
    cleanup()
    show({ status: 'error', data: null, error: 'The server is not there.' })
    expect(screen.getByRole('alert').textContent).toContain('The server is not there.')
  })
})

describe('where the agents stand, on the system page', () => {
  const saved: AgentRecord = real.run.saved.agent

  it('says nothing about the agents before the checks have run, though the server already has a record of them', () => {
    expect(real.run.none.agent.state).toBe('not_started')
    show({ status: 'ready', data: real.run.none, error: null })
    expect(screen.queryByLabelText('The agents')).toBeNull()
  })

  it('says it is the saved run, with the server\'s sentence, and never that the agents ran', () => {
    show(ready({ agent: saved }))
    const line = screen.getByLabelText('The agents')
    expect(within(line).getByText('Saved run')).toBeTruthy()
    expect(line.textContent).toContain('These notes are from the saved run: the agents did not run on this machine.')
    expect(line.textContent).not.toContain('Agents ran')
  })

  it('says the agents ran when they did, and says each of the other states in its own word', () => {
    const states: [AgentRecord['state'], string][] = [['ran', 'Agents ran'], ['off', 'Agents off'], ['unavailable', 'Agents unavailable'], ['over_budget', 'Over budget'], ['not_started', 'Agents not started']]
    for (const [state, word] of states) {
      cleanup()
      show(ready({ agent: { state, reason: `The server says ${state}.`, saved: false } }))
      expect(within(screen.getByLabelText('The agents')).getByText(word)).toBeTruthy()
      expect(screen.getByText(`The server says ${state}.`)).toBeTruthy()
    }
  })
})
