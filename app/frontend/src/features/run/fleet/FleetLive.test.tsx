import { screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Agents } from '../../../api/agents'
import { FOLLOW_MS } from '../../../api/polling'
import { anAgents, anAgentsAtWork } from '../../../test/agents'
import { tick } from '../../../test/time'
import { fleet, showing, stage } from './test/fleetPage'

// While the agents work, the diagram says so, live: the node that works carries the running mark and the word, and its figures move as the server's
// next answer says. The mark is the shared one, which holds still for a person who asked for less motion, and the word says it too. Nothing in the
// fleet is the page's own: when the run ends, the mark and the word go with the server's `state`.
const serving: { agents: Agents } = { agents: anAgentsAtWork(3) }
const live = { 'GET /api/agents': () => ({ json: serving.agents }) }

/** The facts of the lead's node, by their names. */
const leadFacts = (): Record<string, string | null | undefined> => Object.fromEntries(
  [...stage('lead').querySelectorAll('.dx-fleet-facts > div')].map((one) => [one.querySelector('dt')?.textContent, one.querySelector('dd')?.textContent]),
)
const leadState = () => stage('lead').querySelector('.dx-fleet-state')

describe('Run: the fleet while the agents work', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.agents = anAgentsAtWork(3)
  })
  afterEach(() => {
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('marks the node that works with the running mark and the word, and no other node', async () => {
    await showing({ agents: serving.agents, answers: live })
    expect(leadState()?.getAttribute('data-state')).toBe('working')
    expect(leadState()?.textContent).toContain('working')
    expect(leadState()?.querySelector('.spinner')).not.toBeNull()
    expect(fleet().querySelectorAll('.dx-fleet-node .spinner')).toHaveLength(1)
  })

  it('hides the mark from a screen reader, and leaves the word to say it', async () => {
    await showing({ agents: serving.agents, answers: live })
    expect(leadState()?.querySelector('.spinner')?.getAttribute('aria-hidden')).toBe('true')
    expect(leadState()?.textContent).toContain('Where it stands: working')
  })

  it('moves the figures of the node as the server\'s next answer says', async () => {
    await showing({ agents: serving.agents, answers: live })
    expect(leadFacts().Calls).toBe('3')
    serving.agents = anAgentsAtWork(9)
    await tick(FOLLOW_MS + 500)
    await waitFor(() => expect(leadFacts().Calls).toBe('9'))
    expect(await screen.findByText('The Chief is working: 9 calls so far, 0 refused by the guard.')).toBeTruthy()
  })

  it('takes the mark and the word away when the server says the run is over, and says how the lead ended', async () => {
    await showing({ agents: serving.agents, answers: live })
    serving.agents = anAgents()
    await tick(FOLLOW_MS + 500)
    await waitFor(() => expect(leadState()?.getAttribute('data-state')).toBe('done'))
    expect(fleet().querySelectorAll('.spinner')).toHaveLength(0)
    expect(leadState()?.textContent).toContain('done')
  })

  it('shows no running mark for a run that is already over when the page is opened', async () => {
    await showing({ agents: anAgents(), answers: { 'GET /api/agents': { json: anAgents() } } })
    expect(fleet().querySelectorAll('.spinner')).toHaveLength(0)
    expect(leadState()?.getAttribute('data-state')).toBe('done')
  })
})
