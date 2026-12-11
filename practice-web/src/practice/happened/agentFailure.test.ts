import { describe, expect, it } from 'vitest'
import type { AgentStatus } from '../../shared/api/types'
import { agentFailure } from './agentFailure'

const ended = (patch: Partial<AgentStatus> = {}): AgentStatus => ({
  running: false, scenario: 'practice', started_at: '2026-11-30T18:10:55Z', exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login', ...patch,
})

describe('a run of the agent that failed', () => {
  it('says Claude Code is not signed in, and what to do, in desk words', () => {
    expect(agentFailure(ended(), 'practice')).toEqual({
      headline: 'The agents could not start',
      lastLine: 'Not logged in · Please run /login',
      fix: "Claude Code isn't signed in on this machine. In a terminal, run `claude`, type /login, then press Start again.",
      exitCode: 1,
    })
  })

  it('points to the facilitator for any other failure, and shows the last line it printed', () => {
    const failure = agentFailure(ended({ last_text: 'Something broke\nError: the model is not available\n', duration_s: 42 }), 'practice')!
    expect(failure.lastLine).toBe('Error: the model is not available')
    expect(failure.fix).toBe('Ask the facilitator to look at it, and show them the line above. Then press Start again.')
    expect(failure.headline).toBe('The agents stopped after 42 s')
  })

  it('says it printed nothing when it printed nothing, and cuts a path of this machine out of its line', () => {
    expect(agentFailure(ended({ last_text: null }), 'practice')!.lastLine).toBe('It printed nothing.')
    expect(agentFailure(ended({ last_text: 'Cannot read /Users/ana/code/premarket-agent/config/routing.json' }), 'practice')!.lastLine).toBe('Cannot read config/routing.json')
  })

  it('is nothing while the agent works, when it ended well, for another day, and before any run', () => {
    expect(agentFailure(ended({ running: true, exit_code: null }), 'practice')).toBeNull()
    expect(agentFailure(ended({ exit_code: 0 }), 'practice')).toBeNull()
    expect(agentFailure(ended(), 'held_out')).toBeNull()
    expect(agentFailure({ running: false, scenario: null, started_at: null }, 'practice')).toBeNull()
    expect(agentFailure(null, 'practice')).toBeNull()
  })
})
