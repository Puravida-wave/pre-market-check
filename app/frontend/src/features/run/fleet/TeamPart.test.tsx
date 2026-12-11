import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LATE_MS, tick } from '../../../test/time'
import { anAgents, TEAM, teamWith } from '../../../test/agents'
import { cellsOf, part, rowsOf, showing } from './test/fleetPage'

// The team on Run, under the fleet's diagram: one table, one row for each agent in the server's order, as GET /agents gives it. The page counts
// nothing and words nothing the server gives. A blank has one of three words. The server's sentence of the run is the note of the fleet's card.
const NAME = 'The team'
/** The team's table is the first in its card; what the agents are doing now stands under it, in a part of the same card. */
const table = () => part(NAME).getByRole('table', { name: 'The agents' })
const rows = () => rowsOf(part(NAME))
const rowOf = (name: string): HTMLElement => {
  const found = rows().find((one) => within(one).getByRole('rowheader').textContent?.startsWith(name))
  if (found === undefined) throw new Error(`The table has no row for ${name}.`)
  return found
}
/** The columns after the name: what it does, model, tools, skills, where it stands, handed, calls, refused, last. */
const DOES = 0
const STATE = 4
const HANDED = 5
const CALLS = 6
const LAST = 8

const ready = async (agents = anAgents()) => {
  await showing({ agents })
  await part(NAME).findByRole('table', { name: 'The agents' })
}

describe('Run: the team, the agents that do steps 7 to 12', () => {
  it('says the server\'s sentence of the run once, whole, in the fleet\'s card; the screen\'s first answer is the run\'s own', async () => {
    await showing()
    const sentence = anAgents().sentence
    expect(screen.getAllByText(sentence)).toHaveLength(1)
    expect(part('The fleet').getByText(sentence)).toBeTruthy()
    expect(document.querySelector('[data-first-answer]')?.textContent).toBe('Step 13 of 16 waits for a person.')
  })

  it('is one table with a row for each agent, in the server\'s order, one button on each row that opens it, and no menu or fold', async () => {
    await ready()
    expect(part(NAME).getAllByRole('table', { name: 'The agents' })).toHaveLength(1)
    expect(rows().map((one) => within(one).getByRole('rowheader').textContent)).toEqual([
      'premarket-run Lead agent', 'systems-connectivity Helper subagent', 'prices-positions Helper subagent', 'risk-changes Helper subagent',
      'forecasts-alphas Helper subagent', 'judge Judge',
    ])
    expect(within(table()).getAllByRole('button').map((button) => button.textContent)).toEqual(
      rows().map((one) => within(one).getByRole('rowheader').textContent),
    )
    expect([...part(NAME).queryAllByRole('menu'), ...part(NAME).queryAllByRole('combobox')]).toEqual([])
  })

  it('shows what each does, its model, its tools and its skills, as the server listed them', async () => {
    await ready()
    expect(cellsOf(rowOf('premarket-run')).slice(0, 4)).toEqual([
      TEAM[0]?.does,
      'claude-opus-5-5',
      'Bash(python3 -m premarket *), Edit(/runs/**), Agent, Skill, Read(/**)',
      'premarket-run, alerts-triage, borrow-followup, escalation-draft',
    ])
    expect(cellsOf(rowOf('systems-connectivity')).slice(1, 4)).toEqual(['claude-sonnet-5-5', 'Read, Grep, Glob', 'alerts-triage'])
  })

  it('shows where it stands in the server\'s word, how many times it was handed work, its calls and how many the guard refused, as given', async () => {
    await ready()
    expect(cellsOf(rowOf('systems-connectivity')).slice(STATE, LAST + 1)).toEqual(['done', '3', '12', '0', '21:47:30 read inputs/practice/alerts_check.csv'])
  })

  it('says "does not apply" for the hand-overs of the lead and of the judge, and a count for a helper, 0 included', async () => {
    await ready()
    expect(cellsOf(rowOf('premarket-run'))[HANDED]).toBe('does not apply')
    expect(cellsOf(rowOf('judge'))[HANDED]).toBe('does not apply')
    expect(cellsOf(rowOf('risk-changes'))[HANDED]).toBe('0')
  })

  it('says "no call" for an agent that made none in the run, with its counts at 0: the guard\'s log was read', async () => {
    await ready()
    expect(cellsOf(rowOf('risk-changes')).slice(STATE, LAST + 1)).toEqual(['not used', '0', '0', '0', 'no call'])
  })

  it('says "not recorded" for what is null and never 0: the judge has no guard record', async () => {
    await ready()
    expect(cellsOf(rowOf('judge')).slice(1, LAST + 1)).toEqual([
      'claude-opus-5-5', 'none', 'none', 'not run', 'does not apply', 'not recorded', 'not recorded', 'not recorded',
    ])
  })

  it('marks a row whose last call the guard refused, in words, and no other row', async () => {
    const last = { at: '2026-12-01T21:51:00Z', text: 'was blocked from running python3 -m premarket approve practice', blocked: true }
    await ready(anAgents({ agents: teamWith('premarket-run', { last }) }))
    expect(cellsOf(rowOf('premarket-run'))[LAST]).toBe('Refused. 21:51:00 was blocked from running python3 -m premarket approve practice')
    expect(within(rowOf('premarket-run')).getByText('Refused.').tagName).toBe('STRONG')
    expect(part(NAME).getAllByText('Refused.')).toHaveLength(1)
  })

  it('says not recorded for every count of a helper when the guard\'s log could not be read, with the server\'s sentence of why, and prints no 0', async () => {
    const problems = [{ part: 'calls', sentence: 'The guard log could not be read, so no call is counted.' }]
    const unread = TEAM.map((one) => ({ ...one, handed: null, calls: null, refused: null, last: null }))
    await showing({ agents: anAgents({ agents: unread, problems }) })
    expect(await part(NAME).findByText(problems[0]?.sentence ?? '')).toBeTruthy()
    const helpers = rows().filter((one) => within(one).getByRole('rowheader').textContent?.endsWith('Helper subagent'))
    expect(helpers.flatMap((one) => cellsOf(one).slice(HANDED, LAST + 1))).toEqual(helpers.flatMap(() => Array<string>(4).fill('not recorded')))
    expect(cellsOf(rowOf('premarket-run'))[HANDED]).toBe('does not apply')
    expect(rows().flatMap((one) => cellsOf(one).slice(CALLS, LAST + 1))).not.toContain('0')
    expect(part(NAME).queryByText('no call')).toBeNull()
  })

  it('says that where an agent stands is not recorded when the server could not read it, with the server\'s sentence of why', async () => {
    const problems = [{ part: 'judge', sentence: 'judge.json cannot be read as a JSON object.' }]
    await showing({ agents: anAgents({ agents: teamWith('judge', { state: null }), problems }) })
    expect(await part(NAME).findByText(problems[0]?.sentence ?? '')).toBeTruthy()
    expect(cellsOf(rowOf('judge'))[STATE]).toBe('not recorded')
    expect(cellsOf(rowOf('premarket-run'))[STATE]).toBe('done')
  })

  it('says the day has no run when the server does, in its sentence, and still lists the team', async () => {
    const sentence = 'Nothing has run the agents for this day yet.'
    const unrun = TEAM.map((one) => ({ ...one, state: 'not run' as const, calls: null, refused: null, last: null }))
    await showing({ agents: anAgents({ sentence, run: null, agents: unrun }) })
    expect(await screen.findByText(sentence)).toBeTruthy()
    expect(rows().map((one) => cellsOf(one)[STATE])).toEqual(TEAM.map(() => 'not run'))
  })

  it('keeps the what-it-does sentence of each agent whole, as written', async () => {
    await ready()
    expect(cellsOf(rowOf('judge'))[DOES]).toBe('Marks drafts in the evals only.')
  })
})

describe('Run: the team, when the server cannot give or lists nothing', () => {
  it('says that the agents could not be read, in the server\'s words, in the fleet\'s card: no diagram, no team, and the rest of Run still there', async () => {
    await showing({
      wait: false,
      answers: { 'GET /api/agents': { status: 409, json: { error: { code: 'unreadable', message: 'The agents\' briefs cannot be read.' } } } },
    })
    await screen.findByRole('region', { name: 'The fleet' })
    expect(await part('The fleet').findByText("The agents could not be read: The agents' briefs cannot be read.")).toBeTruthy()
    expect(screen.queryByRole('list', { name: 'The fleet, in the order a run goes' })).toBeNull()
    expect(screen.queryByRole('region', { name: NAME })).toBeNull()
    expect(await part('The steps').findByRole('table')).toBeTruthy()
  })

  it('says that the server listed no agent, with no table and nothing to turn', async () => {
    await showing({ agents: anAgents({ agents: [] }) })
    expect(await part(NAME).findByText('The server listed no agent.')).toBeTruthy()
    expect(part(NAME).queryByRole('table', { name: 'The agents' })).toBeNull()
    expect(part(NAME).queryAllByRole('button', { name: /premarket-run|judge/ })).toEqual([])
  })
})

describe('Run: the team, while the server has not yet answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says that the agents are being read until the server answers, and draws the rest of Run meanwhile', async () => {
    await showing({ wait: false, answers: { 'GET /api/agents': { json: anAgents(), delayMs: LATE_MS } } })
    await screen.findByRole('region', { name: 'The fleet' })
    expect(await part('The fleet').findByText('Reading the agents.')).toBeTruthy()
    expect(screen.queryByRole('region', { name: NAME })).toBeNull()
    expect(await part('The steps').findByRole('table')).toBeTruthy()
    await tick(LATE_MS)
    expect(await part(NAME).findByRole('table', { name: 'The agents' })).toBeTruthy()
  })
})
