import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ActivityEvent, AgentStatus } from '../../../shared/api/types'
import { event } from '../../test/practiceFixtures'
import { AgentsAtWork } from './AgentsAtWork'

afterEach(cleanup)

const agent = (patch: Partial<AgentStatus> = {}): AgentStatus => ({ running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', ...patch })
const show = (status: AgentStatus | null, activity: ActivityEvent[] = []) => render(<AgentsAtWork agent={status} activity={activity} />)
const region = () => screen.getByRole('region', { name: "The agents' reasoning" })
const heading = () => within(region()).getByRole('heading', { level: 2 }).textContent
const rows = () => within(region()).queryAllByRole('listitem').map((li) => li.textContent)

describe('what the agents are saying', () => {
  it('says the agents have not started, and what will appear, when there is no status and no call', () => {
    show(null)
    expect(heading()).toBe("The agents' reasoning · not started")
    expect(within(region()).getByText("Nothing yet. Start the run, and the lead agent's words and every call it and its helpers make appear here.")).toBeTruthy()
    expect(within(region()).queryByRole('list')).toBeNull()
  })

  it('shows the lead agent\'s last words as it said them, and says it is the last run once it has stopped', () => {
    show(agent({ last_text: 'Handed each flag to its helper, then joined what they found.', exit_code: 0 }))
    expect(heading()).toBe("The agents' reasoning · their last run")
    expect(within(region()).getByText('Handed each flag to its helper, then joined what they found.').className).toBe('agents-words')
    expect(within(region()).queryByText(/^Nothing yet/)).toBeNull()
  })

  it('says the agents are working while they run, with the words they have printed so far', () => {
    show(agent({ running: true, last_text: 'Reading the flags.' }))
    expect(heading()).toBe("The agents' reasoning · working now")
    expect(within(region()).getByText('Reading the flags.')).toBeTruthy()
  })

  it('says the agents are working while they run, before they have said anything', () => {
    show(agent({ running: true, last_text: null }))
    expect(heading()).toBe("The agents' reasoning · working now")
    expect(within(region()).getByText(/^Nothing yet\./)).toBeTruthy()
  })

  it('says they have not started when a status has no words and is not running, and when the words are only blanks', () => {
    show(agent({ last_text: null }))
    expect(heading()).toBe("The agents' reasoning · not started")
    cleanup()
    show(agent({ last_text: '  \n ' }))
    expect(heading()).toBe("The agents' reasoning · not started")
    expect(within(region()).getByText(/^Nothing yet\./)).toBeTruthy()
  })

  it('trims the words, and does not make any up', () => {
    show(agent({ last_text: '\n  Not logged in · Please run /login  \n' }))
    expect(within(region()).getByText('Not logged in · Please run /login')).toBeTruthy()
  })
})

describe('the calls they make', () => {
  it('lists the calls of the hook and of the agents, oldest first, each with when and who made it', () => {
    show(agent({ running: true }), [
      event(1, 'ran python3 -m premarket run practice', { actor: 'agent' }),
      event(2, 'handed work to prices-positions', { actor: 'agent', kind: 'delegate', source: 'agent' }),
      event(3, 'read inputs/practice/borrow_check.csv', { actor: 'prices-positions', kind: 'read' }),
    ])
    expect(rows()).toEqual([
      '07:50:01Z lead ran python3 -m premarket run practice',
      '07:50:02Z lead handed work to prices-positions',
      '07:50:03Z prices-positions read inputs/practice/borrow_check.csv',
    ])
  })

  it('names the lead for its own calls: the ones the log names agent, from the guard and from the app, and the ones with no name', () => {
    show(agent({ running: true }), [
      event(1, 'read inputs/practice/alerts_check.csv', { actor: 'agent', kind: 'read', run: true }),
      event(2, 'handed work to systems-connectivity', { actor: 'agent', kind: 'delegate', source: 'agent' }),
      event(3, 'wrote runs/practice/findings.json', { actor: '', kind: 'write', run: true }),
    ])
    expect(rows()).toEqual([
      '07:50:01Z lead read inputs/practice/alerts_check.csv',
      '07:50:02Z lead handed work to systems-connectivity',
      '07:50:03Z lead wrote runs/practice/findings.json',
    ])
    expect(within(region()).queryByText('agent')).toBeNull()   // the log's own word for the lead is never printed
  })

  it('names a helper by its own name, beside the lead', () => {
    show(agent({ running: true }), [
      event(1, 'read inputs/practice/borrow_check.csv', { actor: 'prices-positions', kind: 'read', run: true }),
      event(2, 'read inputs/practice/alerts_check.csv', { actor: 'systems-connectivity', kind: 'read', run: true }),
      event(3, 'wrote runs/practice/findings.json', { actor: 'agent', kind: 'write', run: true }),
    ])
    expect(within(region()).getAllByRole('listitem').map((li) => li.querySelector('b')!.textContent)).toEqual(['prices-positions', 'systems-connectivity', 'lead'])
  })

  it('shows the last fourteen calls', () => {
    show(agent({ running: true }), Array.from({ length: 20 }, (_, i) => event(i + 1, `ran step ${i + 1}`)))
    const listed = rows()
    expect(listed).toHaveLength(14)
    expect(listed[0]).toContain('ran step 7')
    expect(listed[13]).toContain('ran step 20')
  })

  it('leaves out what the engine and a person did: they are not the agents', () => {
    show(agent({ running: true }), [
      event(1, 'ran steps 1 to 6 for practice at 07:45', { source: 'engine', actor: 'engine' }),
      event(2, 'saved who they are: Ana Ruiz, AOMC analyst', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }),
      event(3, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
    ])
    expect(rows()).toEqual(['07:50:03Z Claude Code read inputs/practice/alerts_check.csv'])
  })

  it('marks a call the guard stopped with a stopped chip, and no other', () => {
    show(agent({ running: true }), [
      event(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
      event(2, 'was blocked from reading /etc/hosts', { kind: 'blocked', blocked: true, actor: 'agent' }),
      event(3, 'held the run: The last write (findings.json) is later than the last number check.', { kind: 'blocked', blocked: true, actor: 'stop check' }),
    ])
    const listed = within(region()).getAllByRole('listitem')
    expect(within(listed[1]!).getByText('stopped').className).toContain('chip')
    expect(listed[1]!.getAttribute('data-blocked')).toBe('true')
    expect(within(listed[0]!).queryByText('stopped')).toBeNull()
    expect(within(listed[2]!).queryByText('stopped')).toBeNull()   // the stop check holding a run is not a call that was stopped
    expect(within(region()).getAllByText('stopped')).toHaveLength(1)
  })

  it('shows the calls with the words, and the calls without the words', () => {
    show(null, [event(1, 'ran python3 -m premarket run practice', { actor: 'agent' })])
    expect(heading()).toBe("The agents' reasoning · not started")
    expect(within(region()).getByText(/^Nothing yet\./)).toBeTruthy()
    expect(rows()).toEqual(['07:50:01Z lead ran python3 -m premarket run practice'])
  })
})
