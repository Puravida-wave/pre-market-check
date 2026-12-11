import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { anAgents, HOOKS, TEAM, teamWith } from '../../../test/agents'
import { aRunPipeline } from '../../../test/runSteps'
import { diagram, fleet, showing, stage } from './test/fleetPage'

// The fleet as a diagram: the stages of a run in order, the agents and the hooks that stand in them. Every step, figure and word is the server's.
const NAME = 'The fleet'
const node = (name: string): HTMLElement => {
  const found = diagram().getByRole('button', { name: new RegExp(`^${name}`) }).closest('article')
  if (found === null) throw new Error(`There is no node for ${name}.`)
  return found
}
const factsOf = (card: HTMLElement): Record<string, string> => Object.fromEntries(
  [...card.querySelectorAll('.dx-fleet-facts > div')].map((one) => [one.querySelector('dt')?.textContent, one.querySelector('dd')?.textContent]),
)

describe('Run: the fleet, in the order a run goes', () => {
  it('lists the stages from the checks to a person, and the recheck that starts the lead again', async () => {
    await showing()
    const names = [...fleet().children].map((one) => one.getAttribute('data-stage'))
    expect(names).toEqual(['code', 'lead', 'helpers', 'findings', 'number', 'judge', 'person', 'recheck'])
  })

  it('starts with code: the steps of code before the lead, each as the pipeline says it, the phase\'s own name over them', async () => {
    await showing()
    const code = within(stage('code'))
    expect(code.getByRole('heading', { name: 'Code finds what is wrong' })).toBeTruthy()
    expect(code.getAllByRole('link').map((one) => one.textContent)).toEqual([
      'Start', 'Market clocks', 'Read the data', 'Run the checks', 'Give each item an outcome', 'Set each status',
    ])
    expect(code.getByText('23 flags with file and line, 5 candidate threads -> runs/practice/evidence.md')).toBeTruthy()
    expect(code.getByRole('link', { name: 'Read the data' }).getAttribute('href')).toBe('#/run/load')
  })

  it('draws the lead, then the four helper subagents side by side in the server\'s order, each a button, and the judge apart from both', async () => {
    await showing()
    expect(within(stage('lead')).getAllByRole('button').map((one) => one.textContent)).toEqual(['premarket-run'])
    expect(within(stage('helpers')).getAllByRole('button').filter((one) => TEAM.some((agent) => agent.name === one.textContent)).map((one) => one.textContent))
      .toEqual(['systems-connectivity', 'prices-positions', 'risk-changes', 'forecasts-alphas'])
    expect(within(stage('judge')).getAllByRole('button').map((one) => one.textContent)).toEqual(['judge'])
  })

  it('names each kind in the owner\'s words: lead agent, helper subagents, the judge', async () => {
    await showing()
    expect(within(node('premarket-run')).getByText('Lead agent')).toBeTruthy()
    expect(within(node('systems-connectivity')).getByText('Helper subagent')).toBeTruthy()
    expect(within(node('judge')).getByText('Judge')).toBeTruthy()
  })

  it('shows a helper\'s stream by its checks, named as the evidence sheet names them, with its model, tools, skills and this run\'s figures', async () => {
    await showing()
    expect(factsOf(node('prices-positions'))).toEqual({
      'Checks': 'Close prices, Positions, Suggested manual trades, Borrow',
      'Model': 'claude-sonnet-5-5',
      'Tools': 'Read, Grep, Glob',
      'Finding skills': 'borrow-followup, position-break',
      'Handed': '2',
      'Calls': '9',
      'Refused': '0',
    })
    expect(within(node('prices-positions')).getByText('done')).toBeTruthy()
  })

  it('shows the lead\'s model, tools, skills, calls and refusals, and no hand-over: nobody hands the lead work', async () => {
    await showing()
    expect(factsOf(node('premarket-run'))).toEqual({
      'Model': 'claude-opus-5-5',
      'Tools': 'Bash(python3 -m premarket *), Edit(/runs/**), Agent, Skill, Read(/**)',
      'Skills': 'premarket-run, alerts-triage, borrow-followup, escalation-draft',
      'Calls': '41',
      'Refused': '1',
    })
  })

  it('shows the judge\'s votes for each draft, and leaves the questions of its rubric to its panel: a screen holds 300 words at most', async () => {
    await showing()
    const facts = factsOf(node('judge'))
    expect(facts['Votes']).toBe('3 votes a draft')
    expect(facts['Model']).toBe('claude-opus-5-5')
    expect(facts).not.toHaveProperty('Rubric questions')
    expect(within(node('judge')).queryAllByRole('listitem')).toEqual([])
    expect(screen.queryByText(TEAM[5]?.judging?.questions[0]?.question ?? '')).toBeNull()
  })

  it('says not recorded where a figure is null, and never 0: the judge has no guard record, a helper without a log has no count', async () => {
    const unread = teamWith('risk-changes', { handed: null, calls: null, refused: null, state: null })
    await showing({ agents: anAgents({ agents: unread }) })
    expect(factsOf(node('risk-changes'))).toMatchObject({ Handed: 'not recorded', Calls: 'not recorded', Refused: 'not recorded' })
    expect(within(node('risk-changes')).getByText('not recorded', { selector: '.dx-fleet-state .dx-not-recorded' })).toBeTruthy()
  })

  it('says each step of a stage as the pipeline gives it: the lead\'s, the helpers\', the drafts, the number check, the judge, a person', async () => {
    await showing()
    expect(within(stage('lead')).getByText('The agent wrote findings.json.')).toBeTruthy()
    expect(within(stage('helpers')).getByText('21 open items went to 4 investigators.')).toBeTruthy()
    expect(within(stage('findings')).getAllByRole('link').map((one) => one.textContent)).toEqual(['Link the findings', 'Draft the message'])
    expect(within(stage('number')).getByText('0 of 0 citations hold.')).toBeTruthy()
    expect(within(stage('judge')).getByRole('link', { name: 'Judges' }).getAttribute('href')).toBe('#/run/judge')
    expect(within(stage('person')).getAllByRole('link').map((one) => one.textContent)).toEqual(['Approve the words', 'Hold or trade'])
  })

  it('marks who does what as the Run steps do: code, AI and a person, each a word and a shape', async () => {
    await showing()
    const marks = (name: string) => [...stage(name).querySelectorAll('.dx-whomark, .dx-stepmark')].map((one) => one.getAttribute('data-who'))
    expect(new Set(marks('code'))).toEqual(new Set(['code']))
    expect(marks('lead')).toContain('agent')
    expect(new Set(marks('person'))).toEqual(new Set(['person']))
    expect(within(stage('person')).getByText('Person', { selector: '.dx-whomark' })).toBeTruthy()
  })

  it('shows the recheck, step 15, as the server gives it (code), and says that the Recheck button then starts the lead again', async () => {
    const pipeline = aRunPipeline()
    await showing({ pipeline })
    const recheck = within(stage('recheck'))
    expect(recheck.getByText('Recheck: code, then the lead again')).toBeTruthy()
    expect(recheck.getByText('The Recheck button runs this step, which is code, and then starts the lead agent on what changed.')).toBeTruthy()
    expect(recheck.getByRole('link', { name: 'Recheck' }).getAttribute('href')).toBe('#/run/recheck')
    expect(recheck.getByText('Code', { selector: '.sr-only' })).toBeTruthy()
  })

  it('says its steps are not recorded when the pipeline lists none of them, and still draws the agents', async () => {
    await showing({ pipeline: aRunPipeline({ steps: [] }) })
    expect(within(stage('code')).getByText('not recorded')).toBeTruthy()
    expect(within(stage('helpers')).getAllByRole('button')).toHaveLength(4 + HOOKS.filter((hook) => ['PreToolUse', 'SubagentStop'].includes(hook.event)).length)
    expect(screen.getAllByText('not recorded').length).toBeGreaterThan(3)
  })

  it('is not drawn when the pipeline could not be read: Run says so, in the server\'s sentence, and draws no part of the run', async () => {
    await showing({
      wait: false,
      answers: { 'GET /api/pipeline': { status: 409, json: { error: { code: 'unreadable', message: 'The run file could not be read.' } } } },
    })
    expect(await screen.findByText('The run file could not be read.')).toBeTruthy()
    expect(screen.queryByRole('list', { name: 'The fleet, in the order a run goes' })).toBeNull()
    expect(screen.queryByRole('region', { name: NAME })).toBeNull()
  })

  it('says that the server listed no helper subagent, and makes none up', async () => {
    await showing({ agents: anAgents({ agents: TEAM.filter((agent) => agent.role !== 'helper') }) })
    expect(within(stage('helpers')).getByText('The server listed no helper subagent.')).toBeTruthy()
  })
})
