import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../../shared/api/errors'
import { sessionStore } from '../../state/session'
import { ActionButton } from './ActionButton'
import { perform, loadSavedRun } from './actions'

vi.mock('./actions', () => ({ perform: vi.fn(), loadSavedRun: vi.fn() }))
vi.mock('../../state/live', () => ({ useLive: (select: (s: unknown) => unknown) => select({ agent: null }) }))

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  sessionStore.set({ handover: null, ready: null })
})

const press = async () => { await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Start' })) }) }

describe('the button of a task', () => {
  it('says plainly that the guard is not working when the agent will not start for that', async () => {
    vi.mocked(perform).mockRejectedValue(new ApiError(503, 'guard_not_working', 'The guard hook did not answer.'))
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    await press()
    expect(screen.getByText("The guard isn't working on this machine, so the agent won't start. Ask the facilitator.")).toBeTruthy()
  })

  it('says what the server said for any other refusal, and nothing when it worked', async () => {
    vi.mocked(perform).mockRejectedValueOnce(new ApiError(409, 'agent_running', 'The agent is already working on this day.'))
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    await press()
    expect(screen.getByText('The agent is already working on this day.')).toBeTruthy()
    vi.mocked(perform).mockResolvedValueOnce(undefined)
    await press()
    expect(screen.queryByText('The agent is already working on this day.')).toBeNull()
  })

  it('offers the saved run beside Start, for a run that failed or hit a rate limit, and says when it is loaded', async () => {
    vi.mocked(loadSavedRun).mockResolvedValue(undefined)
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    expect(screen.getByText(/If the run fails or hits a rate limit, use the saved run/)).toBeTruthy()
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Use the saved run' })) })
    expect(loadSavedRun).toHaveBeenCalledWith('practice')
    expect(screen.getByText('The saved run is loaded.')).toBeTruthy()
  })

  it('says under Start what the live check of this machine finds, and says nothing of how an earlier start ended', () => {
    const reason = 'Claude Code 2.1.98 is older than 2.1.284, which the pinned models need.'
    const ready = (level: 'ok' | 'fix') => ({ checks: [{ key: 'claude', ok: true, level: 'ok' as const, text: 'Claude Code is installed.' }, { key: 'version', ok: level === 'ok', level, text: level === 'fix' ? reason : 'Claude Code 2.1.333.' }], summary: '' })
    sessionStore.set({ handover: null, ready: ready('fix') })
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    expect(screen.getByText(/The agents cannot start on this machine yet\. Claude Code 2\.1\.98 is older than 2\.1\.284/)).toBeTruthy()
    expect(screen.getByText(/Until then, use the saved run/)).toBeTruthy()
    cleanup()
    sessionStore.set({ handover: null, ready: ready('ok') })
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    expect(screen.queryByText(/cannot start on this machine/)).toBeNull()
    expect(screen.getByText(/If the run fails or hits a rate limit, use the saved run/)).toBeTruthy()
    cleanup()
    sessionStore.set({ handover: null, ready: ready('fix') })
    render(<ActionButton action={{ kind: 'engine', label: 'Run' }} day="practice" />)
    expect(screen.queryByText(/cannot start on this machine/)).toBeNull()
  })

  it('says what the server said when the saved run cannot be loaded, and has no saved run for a button that is not Start', async () => {
    vi.mocked(loadSavedRun).mockRejectedValue(new ApiError(404, 'no_saved_run', 'There is no saved run for this day.'))
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Use the saved run' })) })
    expect(screen.getByText('There is no saved run for this day.')).toBeTruthy()
    cleanup()
    render(<ActionButton action={{ kind: 'engine', label: 'Run' }} day="practice" />)
    expect(screen.queryByRole('button', { name: 'Use the saved run' })).toBeNull()
  })

  // The three ways the switch can be off, each with the sentence the server gives (from the controls lead's note: starting the agent to capture them is not allowed here).
  it.each([
    'The agent stage is switched off in config/flags.json, so nothing has been looked into yet.',
    'config/flags.json is missing, so the agent stage stays off until a person puts it back.',
    'config/flags.json has no agent_enabled setting, so the agent stage stays off until a person adds it.',
  ])('says the one sentence the server gives when the agent stage is switched off, as it comes, and not that it failed: %s', async (sentence) => {
    vi.mocked(perform).mockRejectedValue(new ApiError(409, 'agent_switched_off', sentence))
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    await press()
    expect(screen.getByRole('alert').textContent).toBe(sentence)
  })

  it('says what the server said when a decision on record keeps the saved run from loading', async () => {
    const said = 'A decision is on record for practice, so the saved run was not loaded. Nothing was changed.'
    vi.mocked(loadSavedRun).mockRejectedValue(new ApiError(409, 'saved_run_refused', said))
    render(<ActionButton action={{ kind: 'start', label: 'Start' }} day="practice" />)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Use the saved run' })) })
    expect(screen.getByText(said)).toBeTruthy()
    expect(screen.queryByText('The saved run is loaded.')).toBeNull()
  })
})
