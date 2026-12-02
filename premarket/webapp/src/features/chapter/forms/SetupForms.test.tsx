import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { claude, terminal } from '../../terminal/session'
import { ClaudeLiveStatus, ReadySummary } from './SetupForms'

afterEach(() => {
  cleanup()
  terminal.state.set({ phase: 'starting', exitCode: null, message: null })
  terminal.mode.set('claude')
  claude.status.set('starting')
})

describe('the live status of Claude Code at the sign in', () => {
  it('says what the panel says, and follows it when it changes', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    claude.status.set('login')
    render(<ClaudeLiveStatus />)
    expect(screen.getByRole('status').textContent).toBe("Claude Code isn't signed in: type /login here")
    expect(screen.getByRole('status').getAttribute('data-tone')).toBe('wait')
    act(() => claude.status.set('ready'))
    expect(screen.getByRole('status').textContent).toBe('Claude Code is ready')
    expect(screen.getByRole('status').getAttribute('data-tone')).toBe('ok')
  })

  it('says when the panel is a plain terminal, and when it cannot run at all', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    terminal.mode.set('shell')
    render(<ClaudeLiveStatus />)
    expect(screen.getByRole('status').textContent).toBe('The panel below runs your own shell: switch it to Claude Code to sign in there.')
    expect(screen.getByRole('status').getAttribute('data-tone')).toBe('wait')
    cleanup()
    terminal.mode.set('claude')
    terminal.state.set({ phase: 'unavailable', exitCode: null, message: null })
    render(<ClaudeLiveStatus />)
    expect(screen.getByRole('status').textContent).toBe('Claude Code cannot run in this panel on this machine. Type claude in your own terminal, in the premarket-agent folder.')
  })
})

describe('the line to tell the facilitator', () => {
  const ready = { checks: [], summary: 'NOT READY | fix: guard_hook | python3 ok' }

  it('says to press Check first when there is no line yet', () => {
    render(<ReadySummary ready={null} />)
    expect(screen.getByText(/Press Check in the third task/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Copy' })).toBeNull()
  })

  it('shows the summary, a Copy button, and where to paste it', async () => {
    const write = vi.fn(async () => undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    render(<ReadySummary ready={ready} />)
    expect(screen.getByText('NOT READY | fix: guard_hook | python3 ok')).toBeTruthy()
    expect(screen.getByText('Paste this in the chat.')).toBeTruthy()
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Copy' })) })
    expect(write).toHaveBeenCalledWith('NOT READY | fix: guard_hook | python3 ok')
    expect(screen.getByRole('button', { name: 'Copied' })).toBeTruthy()
  })
})
