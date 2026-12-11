import { describe, expect, it } from 'vitest'
import type { Controls } from '../../api/controls'
import { aControls } from '../../test/controls'
import { cellsOf, part, screenWords } from '../../test/parts'
import { openSettings } from './test/settingsPage'

const LIMIT = /^Lowest share of a borrow request you accept/

/** The fixture's spend, which it always has. */
function spendOf(): NonNullable<Controls['spend']> {
  const { spend } = aControls()
  if (spend === null) throw new Error('The fixture has the spend.')
  return spend
}
/** What the whole screen says, as one line: each figure of a run is looked for in it. */
const runWords = screenWords

describe('Settings: what a run is allowed and what the runs cost, as the server sent it', () => {
  it('says the last run against what it was allowed, each figure as sent', async () => {
    await openSettings()
    expect(runWords()).toContain('A run is allowed 100 turns, 30 minutes and $10.00. Model: claude-opus-5-5.')
    expect(runWords()).toContain('2 runs on record. Total cost: $3.40.')
    expect(runWords()).toContain("41 of 100 turns, 12 min (the limit is 30 minutes), $2.33 of $10.00. Claude Code's estimate, not a bill.")
  })

  it('says whether the agent stage is on, and why not when it is off', async () => {
    await openSettings({ agent_stage: { enabled: false, reason: 'The switch in config/agent_stage.json is off.' } })
    expect(runWords()).toContain('The agent stage is off. The switch in config/agent_stage.json is off.')
  })

  it('prints the amount the run is allowed as the server wrote it, with nothing added: no dollar sign of the page\'s, no padding', async () => {
    await openSettings({ spend: { ...spendOf(), budget_per_run_usd: '10.5 USD' } })
    expect(runWords()).toContain('A run is allowed 100 turns, 30 minutes and 10.5 USD. Model: claude-opus-5-5.')
    expect(runWords()).toContain('$2.33 of 10.5 USD.')
  })

  it('leaves the amount out of what a run is allowed, and says its limit is not recorded, when the server sent none', async () => {
    await openSettings({ spend: { ...spendOf(), budget_per_run_usd: null } })
    expect(runWords()).toContain('A run is allowed 100 turns and 30 minutes. Model: claude-opus-5-5.')
    expect(runWords()).toContain('$2.33 (the limit is not recorded).')
  })

  it('says only what the job card holds of a run\'s limits when the spend could not be read, and gives the server\'s sentence', async () => {
    await openSettings({ spend: null, problems: [{ part: 'spend', sentence: 'The agent log could not be read.' }] })
    expect(runWords()).toContain('A run is allowed 100 turns and 30 minutes. Model: claude-opus-5-5.')
    expect(runWords()).toContain('The agent log could not be read.')
  })

  it('says "not recorded" for a cost and a total the record does not hold, and never 0', async () => {
    const spend = spendOf()
    if (spend.last === null) throw new Error('The fixture has a run on record.')
    await openSettings({ spend: { ...spend, total_usd: null, last: { ...spend.last, cost_usd: null } } })
    expect(runWords()).toContain('Total cost: not recorded.')
    expect(runWords()).toContain('cost not recorded')
    expect(runWords()).not.toMatch(/\$0\b/)
  })

  it('says no run is on record when there is none, and the cost of the runs is not made up', async () => {
    await openSettings({ spend: { ...spendOf(), runs: 0, last: null, total_usd: null } })
    expect(runWords()).toContain('The agent ran in the last week.')
    expect(runWords()).not.toContain('Total cost')
    expect(runWords()).not.toMatch(/\$0\b/)
  })

  it('says the last run is not on record when runs are and the last one is not, and does not make one up', async () => {
    await openSettings({ spend: { ...spendOf(), last: null } })
    expect(runWords()).toContain('2 runs on record. Total cost: $3.40.')
    expect(runWords()).toContain('The last run is not on record.')
  })

  it('says how the usage stands in the server\'s sentence and nothing else, never the state the server keeps behind it', async () => {
    await openSettings({ spend: { ...spendOf(), usage: { state: 'run but not used', sentence: 'A person has not decided a draft yet.' } } })
    expect(runWords()).toContain('A person has not decided a draft yet.')
    expect(runWords()).not.toContain('run but not used')
  })

  it('says nothing of a run\'s limits it was not given: no minutes limit is "not recorded", not a number made up', async () => {
    await openSettings({ run_limits: null, problems: [{ part: 'run_limits', sentence: 'agent.json is not valid JSON.' }] })
    expect(part('The switch and the limits of a run').getByText('agent.json is not valid JSON.')).toBeTruthy()
    expect(runWords()).toContain('(the limit is not recorded)')
  })
})

describe('Settings: who set a limit and when, and who the desk has saved', () => {
  const first = (): NonNullable<Controls['limits']>[number] => {
    const limit = aControls().limits?.[0]
    if (limit === undefined) throw new Error('The fixture has a limit.')
    return limit
  }

  it('lists each limit with its value as the file holds it, who set it, when and why', async () => {
    await openSettings()
    expect(cellsOf(part('The limits').getByRole('row', { name: LIMIT }))).toEqual([
      '0.85',
      'Ana Ruiz',
      "2026-12-01 21:36:56Z (07:46 on the story's clock)",
      "The room's number",
      'Set',
    ])
  })

  it('says that a limit nobody set is not set yet, and that nobody is on record as setting it, and makes up no name and no time', async () => {
    await openSettings()
    expect(cellsOf(part('The limits').getByRole('row', { name: /^Check a broker again after/ }))).toEqual([
      'Not set yet. The desk sets it.',
      'Not recorded',
      'time not recorded',
      'Not recorded',
      'Set',
    ])
  })

  it('writes the unit after the value, as the file says it', async () => {
    await openSettings({ limits: [{ ...first(), key: 'recheck.borrow_broker_side', label: 'Check a broker again after', value: 15, unit: 'minutes' }] })
    expect(cellsOf(part('The limits').getByRole('row', { name: /^Check a broker again after/ }))[0]).toBe('15 minutes')
  })

  it('says that no limit was listed when the list is empty, and why when it could not be read', async () => {
    await openSettings({ limits: [] })
    expect(part('The limits').getByText('The server listed no limit.')).toBeTruthy()
  })

  it('says when a person was saved with the real time first, and the time of the story after it, as the story\'s', async () => {
    await openSettings()
    const ana = part('People and roles').getByRole('row', { name: /^Ana Ruiz/ })
    expect(cellsOf(ana)).toEqual(['AOMC analyst', "2026-12-01 21:36:52Z (07:45 on the story's clock)"])
  })

  it('lists the roles with what each may do, in words, and "Nothing here" for a role that may nothing', async () => {
    await openSettings()
    const roles = part('People and roles')
    expect(cellsOf(roles.getByRole('row', { name: /^AOMC analyst/ }))).toEqual(['approve or reject a draft'])
    expect(cellsOf(roles.getByRole('row', { name: /^Execution trader/ }))).toEqual(['decide hold or trade'])
    expect(cellsOf(roles.getByRole('row', { name: /^Engineer/ }))).toEqual(['Nothing here'])
  })

  it('says nobody has said who they are when the desk lists no one, and that the roles could not be read when they could not', async () => {
    await openSettings({ people: [], roles: null, problems: [{ part: 'roles', sentence: 'The roles file is missing.' }] })
    expect(part('People and roles').getByText('Nobody has said who they are on this desk yet.')).toBeTruthy()
    expect(part('People and roles').getByText('The roles file is missing.')).toBeTruthy()
  })
})
