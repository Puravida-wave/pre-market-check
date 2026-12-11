import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { goTo } from '../../../test/open'
import { anAgents, TEAM, teamWith } from '../../../test/agents'
import { diagram, main, showing } from './test/fleetPage'

// A press on an agent opens its whole row in the panel on the right: what it is, what it does, where it stands, its last thing, and the way to its calls.
const press = (name: string) => fireEvent.click(diagram().getByRole('button', { name }))
const panel = (title: string) => within(screen.getByRole('dialog', { name: title }))
const words = (field: Element): [string | undefined, string | undefined] => [field.querySelector('dt')?.textContent, field.querySelector('dd')?.textContent]
const fieldsIn = (title: string): Record<string, string | undefined> => (
  Object.fromEntries([...screen.getByRole('dialog', { name: title }).querySelectorAll('.dx-field')].map(words))
)

describe('Run: an agent opens in the panel on the right', () => {
  it('opens a helper with its whole row: its kind in the owner\'s words, its stream\'s checks by id and name, its figures and its last call', async () => {
    await showing()
    press('systems-connectivity')
    expect(fieldsIn('systems-connectivity, Helper subagent')).toMatchObject({
      'What it is': 'One of the four in .claude/agents. Only the lead starts it, and it can only read.',
      'What it does': TEAM[1]?.does,
      'Model': 'claude-sonnet-5-5',
      'Tools': 'Read, Grep, Glob',
      'Finding skills': 'alerts-triage',
      'Stream': 'systems-connectivity',
      'Handed': '3',
      'Where it stands': 'done',
      'Calls': '12',
      'Refused by the guard': '0',
      'Last thing it did': '21:47:30 read inputs/practice/alerts_check.csv',
    })
    expect(panel('systems-connectivity, Helper subagent').getAllByRole('listitem').map((one) => one.textContent)).toEqual([
      '0 Trading hours and applicability', '4 Order books', '5 Admiral alerts', '7 Tyburn health',
    ])
  })

  it('opens the lead as the main session that runs the skill, and says whether the last run was a recheck', async () => {
    await showing()
    press('premarket-run')
    expect(fieldsIn('premarket-run, Lead agent')['What it is']).toBe('The main session that runs the skill premarket-run.')
    expect(fieldsIn('premarket-run, Lead agent')['The last run was']).toBe('A run of the agents')
  })

  it('says a recheck started the lead when the server says the last run was a recheck', async () => {
    const run = { mode: 'recheck' as const, started_at: '2026-12-01T21:40:00Z', finished_at: null, outcome: null }
    await showing({ agents: anAgents({ run, running: true }) })
    press('premarket-run')
    expect(fieldsIn('premarket-run, Lead agent')['The last run was']).toBe('A recheck: step 15 in code, then the lead agent on what changed')
  })

  it('opens the judge as a separate agent that is not a subagent of the lead, with its votes and the whole rubric, and the way to Evals', async () => {
    await showing()
    press('judge')
    const dialog = panel('judge, Judge')
    expect(fieldsIn('judge, Judge')['What it is']).toBe('A separate agent, not a subagent of the lead: the settings refuse the lead the right to start it.')
    expect(fieldsIn('judge, Judge')['Votes a draft']).toBe('3 votes a draft')
    expect(dialog.getAllByRole('listitem').map((one) => one.textContent)).toEqual(TEAM[5]?.judging?.questions.map((one) => one.question))
    expect(dialog.getByRole('link', { name: 'Open the Evals screen →' }).getAttribute('href')).toBe('#/evals')
    expect(dialog.getByRole('link', { name: 'Open its calls in the logs →' }).getAttribute('href')).toBe('#/logs')
  })

  it('says not recorded for a judge whose votes the server could not read', async () => {
    const problems = [{ part: 'judging', sentence: 'judge.json cannot be read.' }]
    await showing({ agents: anAgents({ agents: teamWith('judge', { judging: null }), problems }) })
    expect(await main().findByText('judge.json cannot be read.')).toBeTruthy()
    press('judge')
    expect(fieldsIn('judge, Judge')['Votes a draft']).toBe('not recorded')
  })

  it('gives the keyboard back to the node it opened from, and closes with Escape', async () => {
    await showing()
    const button = diagram().getByRole('button', { name: 'risk-changes' })
    button.focus()
    fireEvent.click(button)
    await screen.findByRole('dialog', { name: 'risk-changes, Helper subagent' })
    fireEvent(screen.getByRole('dialog', { name: 'risk-changes, Helper subagent' }), new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(button))
  })

  it('opens the agent the address names, #/run/agents/<name>, so that a link from the Run steps arrives on its node, and closes back to #/run', async () => {
    await showing({ hash: '/run/agents/prices-positions' })
    expect(await screen.findByRole('dialog', { name: 'prices-positions, Helper subagent' })).toBeTruthy()
    fireEvent.click(panel('prices-positions, Helper subagent').getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.hash).toBe('#/run')
    expect(main().getByRole('region', { name: 'The fleet' })).toBeTruthy()
  })

  it('writes the address of an agent when its node is pressed, and the Back button closes it', async () => {
    await showing()
    press('risk-changes')
    await screen.findByRole('dialog', { name: 'risk-changes, Helper subagent' })
    expect(window.location.hash).toBe('#/run/agents/risk-changes')
    window.history.back()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.hash).toBe('#/run')
  })

  it('opens the judge by its address, although a step of Run has the key `judge`: #/run/judge is that step, #/run/agents/judge is the agent', async () => {
    await showing({ hash: '/run/agents/judge' })
    expect(await screen.findByRole('dialog', { name: 'judge, Judge' })).toBeTruthy()
    expect(screen.queryByRole('dialog', { name: /Step 12/ })).toBeNull()
    await goTo('#/run/judge')
    expect(await screen.findByRole('dialog', { name: /Step 12/ })).toBeTruthy()
    expect(screen.queryByRole('dialog', { name: 'judge, Judge' })).toBeNull()
  })

  it('opens nothing for an address that names no agent, and does not fail', async () => {
    await showing({ hash: '/run/agents/nobody' })
    expect(screen.queryByRole('dialog')).toBeNull()
    await goTo('#/run/agents/risk-changes')
    expect(await screen.findByRole('dialog', { name: 'risk-changes, Helper subagent' })).toBeTruthy()
  })

  it('opens nothing for the address of the part with no name, #/run/agents', async () => {
    await showing({ hash: '/run/agents' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(main().getByRole('region', { name: 'The fleet' })).toBeTruthy()
  })
})

describe('Run: the links of the Run steps panel lead to the fleet on Run, and none is dead', () => {
  const openSteps = async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Run steps' }))
    return within(await screen.findByRole('dialog', { name: 'Run steps' }))
  }

  it('opens a helper in the fleet\'s panel from its link at step 8, and the steps panel gives way to it', async () => {
    await showing()
    const steps = await openSteps()
    fireEvent.click(await steps.findByRole('link', { name: 'systems-connectivity' }))
    expect(await screen.findByRole('dialog', { name: 'systems-connectivity, Helper subagent' })).toBeTruthy()
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Run steps' })).toBeNull())
    expect(window.location.hash).toBe('#/run/agents/systems-connectivity')
  })

  it('opens the lead from step 7 and the judge from step 12, and every link of an agent in the panel is one the fleet has a node for', async () => {
    await showing()
    const steps = await openSteps()
    const links = (await steps.findAllByRole('link')).filter((link) => link.getAttribute('href')?.startsWith('#/run/agents/'))
    const names = links.map((link) => link.textContent)
    expect(names).toEqual(['premarket-run', 'systems-connectivity', 'prices-positions', 'risk-changes', 'forecasts-alphas', 'judge'])
    expect(diagram().getAllByRole('button').map((button) => button.textContent)).toEqual(expect.arrayContaining(names))
  })
})
