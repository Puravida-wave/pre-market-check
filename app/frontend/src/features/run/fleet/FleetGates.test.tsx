import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { anAgents, HOOKS, teamWith } from '../../../test/agents'
import { aControls } from '../../../test/controls'
import { part, showing, stage } from './test/fleetPage'

// The hooks of .claude/settings.json drawn as gates in the flow: the guard before every call of the lead and of every helper, the check when a helper
// ends, the check on an edit, and the stops when the lead ends. A press opens the walls of the harness it stands for, as GET /controls says them.
const NAME = 'The fleet'
const ON_AN_EVENT = /on (Pre|Post|Stop|Subagent)/
const gateNames = (name: string) => (
  within(stage(name)).getAllByRole('button').map((one) => one.textContent).filter((text) => ON_AN_EVENT.test(text ?? ''))
)
const panel = (title: string) => within(screen.getByRole('dialog', { name: title }))

describe('Run: the hooks, drawn as gates', () => {
  it('stands the guard and the helper\'s end check after the helpers, the edit check and the two stops after the lead takes the findings back', async () => {
    await showing()
    expect(gateNames('helpers')).toEqual(['guard.py on PreToolUse', 'quality.py on SubagentStop'])
    expect(gateNames('findings')).toEqual(['quality.py on PostToolUse', 'stop.py on Stop', 'quality.py on Stop'])
  })

  it('says when each runs, in the owner\'s words', async () => {
    await showing()
    expect(within(stage('helpers')).getByText('Before every call of the lead and of every helper')).toBeTruthy()
    expect(within(stage('helpers')).getByText('When a helper ends')).toBeTruthy()
    expect(within(stage('findings')).getByText('After an edit')).toBeTruthy()
    expect(within(stage('findings')).getAllByText('When the lead ends')).toHaveLength(2)
  })

  it('says what the guard refused of each agent this run, as GET /agents gave it, and not recorded where it gave none', async () => {
    await showing({ agents: anAgents({ agents: teamWith('risk-changes', { refused: null }) }) })
    expect(within(stage('helpers')).getByText(
      'premarket-run 1, systems-connectivity 0, prices-positions 0, risk-changes not recorded, forecasts-alphas 0',
    )).toBeTruthy()
  })

  it('opens the walls the guard stands for, as GET /controls says them, and what each agent did this run', async () => {
    await showing()
    fireEvent.click(within(stage('helpers')).getByRole('button', { name: 'guard.py on PreToolUse' }))
    const dialog = panel('guard.py on PreToolUse')
    expect(await dialog.findByText('Holds. The guard hook is wired and refused a test call.')).toBeTruthy()
    expect(dialog.getByText('hook wired')).toBeTruthy()
    expect(dialog.getByText('hook refuses').nextElementSibling?.textContent).toBe('not recorded')
    expect(dialog.getByText('Refuses a call the rules forbid, before it runs.')).toBeTruthy()
    expect(dialog.getByText('premarket-run, this run').nextElementSibling?.textContent).toBe('41 calls, 1 refused')
    expect(dialog.queryByText('judge, this run')).toBeNull()
  })

  it('opens the stop check with its wall, and says so for a hook no wall names', async () => {
    await showing()
    fireEvent.click(within(stage('findings')).getByRole('button', { name: 'stop.py on Stop' }))
    expect(await panel('stop.py on Stop').findByText('Holds. The stop check is wired.')).toBeTruthy()
    expect(panel('stop.py on Stop').getByText('A run cannot end with findings nobody checked.')).toBeTruthy()
    fireEvent.click(panel('stop.py on Stop').getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    fireEvent.click(within(stage('findings')).getByRole('button', { name: 'quality.py on PostToolUse' }))
    expect(await panel('quality.py on PostToolUse').findByText('The harness lists no wall for this hook.')).toBeTruthy()
    expect(panel('quality.py on PostToolUse').getByText('PostToolUse, on Edit|Write|MultiEdit|NotebookEdit')).toBeTruthy()
    expect(panel('quality.py on PostToolUse').getByText('30 seconds')).toBeTruthy()
  })

  it('says a wall does not hold in the server\'s sentence when it does not', async () => {
    const controls = aControls()
    const down = { ok: false, sentence: 'The guard hook is not wired.' }
    const harness = controls.harness === null ? null : controls.harness.map((wall) => (wall.part === 'hook_wired' ? { ...wall, ...down } : wall))
    await showing({ answers: { 'GET /api/controls': { json: { ...controls, harness } } } })
    fireEvent.click(within(stage('helpers')).getByRole('button', { name: 'guard.py on PreToolUse' }))
    expect(await panel('guard.py on PreToolUse').findByText('Does not hold. The guard hook is not wired.')).toBeTruthy()
  })

  it('draws a hook of an event it has no place for at the foot, and none at all when the server listed none', async () => {
    const odd = { event: 'PreCompact', matcher: null, file: 'compact.py', timeout: null, walls: [] }
    await showing({ agents: anAgents({ hooks: [...HOOKS, odd] }) })
    expect(within(stage('other')).getByRole('button', { name: 'compact.py on PreCompact' })).toBeTruthy()
    expect(within(stage('other')).getByText('On PreCompact')).toBeTruthy()
  })

  it('says the hooks could not be read, in the server\'s sentence, and draws no gate that it does not know', async () => {
    const problems = [{ part: 'hooks', sentence: 'The settings file cannot be read as a JSON object.' }]
    await showing({ agents: anAgents({ hooks: null, problems }) })
    expect(await part(NAME).findByText('The settings file cannot be read as a JSON object.')).toBeTruthy()
    expect(within(part(NAME).getByRole('group', { name: 'hooks could not be read' })).getByText('Could not be read.')).toBeTruthy()
    expect(gateNames('helpers')).toEqual([])
  })
})
