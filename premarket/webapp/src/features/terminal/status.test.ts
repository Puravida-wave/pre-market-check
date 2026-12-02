import { describe, expect, it } from 'vitest'
import type { ClaudeStatus } from './claude'
import type { TerminalMode, TerminalPhase } from './session'
import { statusWords } from './status'

const words = (phase: TerminalPhase, mode: TerminalMode, status: ClaudeStatus = 'ready') => statusWords(phase, mode, status)

describe('who is in the terminal and how it is doing, in a few words for the button that names it', () => {
  it('says ready, has a question and not signed in for Claude Code while it runs', () => {
    expect(words('running', 'claude', 'ready')).toBe('Claude Code ready')
    expect(words('running', 'claude', 'question')).toBe('Claude Code has a question')
    expect(words('running', 'claude', 'login')).toBe('Claude Code not signed in')
    expect(words('running', 'claude', 'missing')).toBe('Claude Code not installed')
    expect(words('running', 'claude', 'stopped')).toBe('Claude Code stopped')
    expect(words('running', 'claude', 'starting')).toBe('Claude Code starting')
  })

  it('says where the program stands before it runs, and after', () => {
    expect(words('starting', 'claude')).toBe('Claude Code starting')
    expect(words('exited', 'claude')).toBe('Claude Code stopped')
    expect(words('error', 'claude')).toBe('Claude Code did not start')
    expect(words('error', 'claude', 'missing')).toBe('Claude Code not installed')
    expect(words('unavailable', 'claude')).toBe('unavailable')
  })

  it('names the person\'s own shell while it runs and after', () => {
    expect(words('running', 'shell')).toBe('your own shell ready')
    expect(words('exited', 'shell')).toBe('your own shell stopped')
    expect(words('error', 'shell', 'missing')).toBe('your own shell did not start')
  })
})
