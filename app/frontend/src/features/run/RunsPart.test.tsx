import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aPipeline } from '../../test/answers'
import { aLogs, aRun } from '../../test/logRows'
import { aRunPipeline } from '../../test/runSteps'
import { part } from '../../test/screen'
import { showing } from './test/runPage'

const NAME = 'Runs of the agents'
const cells = (row: HTMLElement) => [...row.querySelectorAll('th, td')].map((cell) => cell.textContent)
const rowsOf = (at: number) => {
  const table = part(NAME).getAllByRole('table')[at]
  if (table === undefined) throw new Error('The card has no such table.')
  return within(table).getAllByRole('row').slice(1)
}

const firstRow = (at: number): HTMLElement => {
  const [first] = rowsOf(at)
  if (first === undefined) throw new Error('The table has a row.')
  return first
}

describe('Run: one card, Runs of the agents, with the earlier runs under them', () => {
  it('lists the runs of the day, oldest first: when each started, how it ended, what it used against what it was allowed, and its models', async () => {
    await showing()
    expect(part(NAME).getAllByRole('table')[0]?.querySelectorAll('thead th')).toHaveLength(4)
    expect(cells(firstRow(0))).toEqual([
      '2026-12-01 21:36:00Z', 'done', '42 of 100 turns, 2 min of 30 min, $1.23 of $10.00', 'claude-opus-5-5, claude-sonnet-5-5',
    ])
  })

  it('says the time a run took and the time its limits gave it as the server wrote them, in their own words, and does no sum or conversion', async () => {
    const limits = { max_turns: 100, max_minutes: 30, max_budget_usd: '$10.00' }
    const timed = aRun({ duration_s: 540, time_used: '9 min', time_allowed: '20 min', limits })
    await showing({ logs: aLogs({ agent_runs: [timed] }) })
    expect(cells(firstRow(0))[2]).toBe('42 of 100 turns, 9 min of 20 min, $1.23 of $10.00')
  })

  it('says the time allowed is not recorded when the record gives none, and the time used is not recorded when it gives none', async () => {
    const half = aRun({ time_used: '9 min', time_allowed: null })
    const none = aRun({ duration_s: 150, time_used: null, time_allowed: '20 min' })
    await showing({ logs: aLogs({ agent_runs: [half, none] }) })
    expect(rowsOf(0).map((row) => cells(row)[2])).toEqual([
      '42 of 100 turns, 9 min (the limit is not recorded), $1.23 of $10.00',
      '42 of 100 turns, time not recorded, $1.23 of $10.00',
    ])
  })

  it('says that the cost is Claude Code\'s estimate and not a bill, once', async () => {
    await showing()
    expect(part(NAME).getAllByText("The cost is Claude Code's estimate, not a bill.")).toHaveLength(1)
  })

  it('says what a run did not record as not recorded, and never as 0 or blank', async () => {
    const bare = aRun({ outcome: '', turns: null, duration_s: null, time_used: null, time_allowed: null, cost_usd: null, models: [], limits: null })
    await showing({ logs: aLogs({ agent_runs: [bare] }) })
    expect(cells(firstRow(0)).slice(1)).toEqual([
      'not recorded', 'turns not recorded, time not recorded, cost not recorded', 'not recorded',
    ])
  })

  it('says that a run recorded with nothing but its mode is not recorded, in every cell it has no figure for', async () => {
    const bare = aRun({
      started_at: null, finished_at: null, outcome: null, note: null, turns: null, duration_s: null, time_used: null, time_allowed: null,
      cost_usd: null, models: null, limits: null,
    })
    await showing({ logs: aLogs({ agent_runs: [bare] }) })
    expect(cells(firstRow(0))).toEqual([
      'not recorded', 'not recorded', 'turns not recorded, time not recorded, cost not recorded', 'not recorded',
    ])
  })

  it('says that the agents have not run for the day when the log holds no run', async () => {
    await showing({ logs: aLogs({ agent_runs: [] }) })
    expect(await part(NAME).findByText('The agents have not run for this day.')).toBeTruthy()
  })

  it('says that the runs could not be read, in the server\'s sentence, when the log holds them as null, and never that none ran', async () => {
    const problems = [{ part: 'agent_runs', sentence: 'The record of the runs is damaged.' }]
    await showing({ logs: aLogs({ agent_runs: null, problems }) })
    const card = part(NAME)
    expect(await card.findByText('The record of the runs is damaged.')).toBeTruthy()
    expect(card.getByRole('group', { name: 'agent runs could not be read' })).toBeTruthy()
    expect(card.queryByText('The agents have not run for this day.')).toBeNull()
  })

  it('says that the runs could not be read, and that the server did not say why, when the runs are null with no sentence', async () => {
    await showing({ logs: aLogs({ agent_runs: null }) })
    expect(await part(NAME).findByText('This part could not be read, and the server did not say why.')).toBeTruthy()
  })

  it('shows the earlier runs of the day under the runs, in the same card, as the server lists them', async () => {
    const history = [
      { run_id: 'practice-1', started_at: '2026-11-04T07:00:00Z', phase: 'pre-open', at: '07:45' },
      { run_id: 'practice-2', started_at: '2026-11-04T07:50:00Z', phase: 'pre-open', at: null },
    ]
    await showing({ pipeline: aRunPipeline({ history }) })
    expect(part(NAME).getByRole('heading', { level: 3, name: 'Earlier runs' })).toBeTruthy()
    expect(rowsOf(1).map(cells)).toEqual([
      ['practice-1', '2026-11-04 07:00:00Z', 'pre-open', '07:45'],
      ['practice-2', '2026-11-04 07:50:00Z', 'pre-open', 'each market at its own time'],
    ])
  })

  it('says that no earlier run is on record when the server lists none', async () => {
    await showing({ pipeline: aPipeline([], { history: [], blocks: [], steps: [] }) })
    expect(part(NAME).getByText('No earlier run is on record for this day.')).toBeTruthy()
  })

  it('shows a run the server lists twice twice, as it came', async () => {
    const same = { run_id: 'practice-1', started_at: '2026-11-04T07:00:00Z', phase: 'pre-open', at: null }
    await showing({ pipeline: aRunPipeline({ history: [same, same] }) })
    expect(rowsOf(1)).toHaveLength(2)
  })

  it('says that the runs could not be read, in the server\'s words, when the log is refused, and still shows the earlier runs', async () => {
    const history = [{ run_id: 'practice-1', started_at: '2026-11-04T07:00:00Z', phase: 'pre-open', at: null }]
    await showing({
      pipeline: aRunPipeline({ history }),
      answers: { 'GET /api/logs': { status: 404, json: { error: { code: 'not_found', message: 'The log is not there.' } } } },
    })
    expect(await part(NAME).findByText(/^The runs of the agents could not be read: The log is not there\./)).toBeTruthy()
    expect(rowsOf(0).map(cells)[0]?.[0]).toBe('practice-1')
  })
})
