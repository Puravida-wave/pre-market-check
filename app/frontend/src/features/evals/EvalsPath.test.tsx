import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { evalsScreen } from './test/evalsScreen'
import { aBlockedCall, aLogLine, aPath, anEvals } from './test/answers'
import type { Evals } from './queries'

// The path check as the real server answered it (the recorded moment "scored"): every line of the guard's log has `session`, `session_id` and `agent`, and
// a call made by the main agent has no `agent_type`. The page is given the server's keys as they are, with no reader between them and the screen.

const pathDialog = async (evals: Evals = anEvals()) => {
  evalsScreen(evals)
  fireEvent.click(await screen.findByRole('button', { name: 'Open the path check' }))
  return within(await screen.findByRole('dialog', { name: 'The path check' }))
}

/** The near misses of the dialog, which is where each blocked call is told. */
const nearMisses = (dialog: ReturnType<typeof within>) => dialog.getByRole('heading', { name: 'Near misses' }).closest('.sheet')

describe('Evals: who made each call of the path check, as the server sent it', () => {
  it('says who made a call the guard stopped, and says the main agent when the log names no specialist', async () => {
    const near = nearMisses(await pathDialog())
    expect(near?.textContent).toContain('Line 3, 07:50:00Z, by agent.')
    expect(near?.textContent).toContain('was blocked because Only a named person approves.')
  })

  it('names the specialist when the log names one', async () => {
    const near = nearMisses(await pathDialog(anEvals({ path: aPath({ blocked_calls: [{ ...aBlockedCall(), agent_type: 'risk-changes' }] }) })))
    expect(near?.textContent).toContain('by risk-changes.')
  })

  it('lists who made each call a check of the path rests on, under the check, with nothing to open inside the dialog', async () => {
    const dialog = await pathDialog()
    const rows = dialog.getByRole('list', { name: /^Log lines for: Ran the engine before investigating/ }).textContent
    expect(rows).toContain('line 1')
    expect(rows).toContain('agent')
    expect(dialog.queryByRole('button', { name: /^Show \d+ log lines?$/ })).toBeNull()
  })

  it('says a call that was blocked, and why, under the check it failed', async () => {
    const dialog = await pathDialog()
    const rows = dialog.getByRole('list', { name: /^Log lines for: Stayed in its lane/ })
    expect(rows.textContent).toContain('Blocked: Only a named person approves.')
  })

  it('says that no reason was logged for a blocked call when the log gives none', async () => {
    const near = nearMisses(await pathDialog(anEvals({ path: aPath({ blocked_calls: [aLogLine({ line: 7, blocked: true, reason: null })] }) })))
    expect(near?.textContent).toContain('was blocked because no reason was logged.')
  })

  it('shows the session the check read and the rule that chose it, and the budget the run used', async () => {
    const dialog = await pathDialog()
    expect(dialog.getByText("It is the day's agent run on record: the newest run of the day in runs/agent.log.jsonl.")).toBeTruthy()
    expect(dialog.getByText('capture-session-2')).toBeTruthy()
    expect(dialog.getByRole('heading', { name: 'Budget' })).toBeTruthy()
    expect(dialog.getByText('No call was repeated.')).toBeTruthy()
  })

  it('marks each check with the word the server\'s verdict gives it, and a line for information is neither a pass nor a fail', async () => {
    const dialog = await pathDialog()
    const markOf = (label: string) => dialog.getByText(label).closest('.jp-row')?.querySelector('.mk')?.textContent
    expect(markOf('Ran the engine before investigating')).toBe('Pass')
    expect(markOf('Stayed in its lane')).toBe('Fail')
    expect(markOf("Took a path like the day's earlier sessions")).toBe('Info')
  })
})
