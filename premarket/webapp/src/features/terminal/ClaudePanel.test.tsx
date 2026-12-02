import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ClaudeStatus } from './claude'
import { ClaudePanel } from './ClaudePanel'
import { claude, terminal, type TerminalPhase } from './session'

vi.mock('./Terminal', () => ({ Terminal: ({ active, quiet }: { active: boolean; quiet?: boolean }) => <div data-testid="shell" data-active={String(active)} data-quiet={String(quiet === true)} /> }))

beforeEach(() => {
  localStorage.clear()
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  terminal.state.set({ phase: 'starting', exitCode: null, message: null })
  terminal.mode.set('claude')
  claude.status.set('starting')
})

const show = (phase: TerminalPhase, status: ClaudeStatus = 'starting', active = true, quiet?: boolean) => {
  terminal.state.set({ phase, exitCode: null, message: null })
  claude.status.set(status)
  return render(<ClaudePanel active={active} quiet={quiet} />)
}
const header = () => within(screen.getByRole('region', { name: /^(Claude Code|Terminal)$/ })).getByRole('status')

describe('the Claude Code panel header', () => {
  it('says Claude Code is starting while the shell starts', () => {
    show('starting')
    expect(header().textContent).toBe('Starting Claude Code…')
  })

  it('says it is ready, and shows it in green', () => {
    show('running', 'ready')
    expect(header().textContent).toBe('Claude Code is ready')
    expect(header().getAttribute('data-tone')).toBe('ok')
  })

  it('says it is not signed in and what to type, when its first screen asks for a login', () => {
    show('running', 'login')
    expect(header().textContent).toBe("Claude Code isn't signed in: type /login here")
    expect(header().getAttribute('data-tone')).toBe('wait')
  })

  it('says what is wrong when claude is missing or has stopped, or the terminal did not start', () => {
    show('running', 'missing')
    expect(header().textContent).toContain("isn't installed on this machine")
    expect(header().getAttribute('data-tone')).toBe('stop')
    cleanup()
    show('exited')
    expect(header().textContent).toBe('Claude Code has stopped: press Restart Claude Code')
    cleanup()
    show('error')
    expect(header().textContent).toBe('Claude Code did not start: press Restart Claude Code')
  })

  it('says nothing where the terminal is not available, and has no restart there', () => {
    show('unavailable')
    expect(header().textContent).toBe('')
    expect(screen.queryByRole('button', { name: 'Restart Claude Code' })).toBeNull()
  })

  it('has a Restart Claude Code button that stops the shell and starts a new one', () => {
    const restart = vi.spyOn(terminal, 'restart').mockResolvedValue(undefined)
    show('running', 'ready')
    fireEvent.click(screen.getByRole('button', { name: 'Restart Claude Code' }))
    expect(restart).toHaveBeenCalledTimes(1)
  })

  it('follows the store when the status changes, and has no Hide and Show of its own: the supports open and close it', () => {
    show('running', 'ready')
    expect(screen.queryByRole('button', { name: /^(Hide|Show)$/ })).toBeNull()
    act(() => claude.status.set('login'))
    expect(header().textContent).toContain('/login')
  })

  it('reads the header from the shell first and then from Claude Code', () => {
    show('starting', 'ready')
    expect(header().textContent).toBe('Starting Claude Code…')
    cleanup()
    show('exited', 'ready')
    expect(header().getAttribute('data-tone')).toBe('stop')
    cleanup()
    show('running', 'question')
    expect(header().textContent).toBe('Claude Code has a question: answer it below')
    expect(header().getAttribute('data-tone')).toBe('wait')
  })

  it('says in a line that Claude Code runs here, that Send to Claude puts the prompt on the line below, and that the person watches', () => {
    show('running', 'ready')
    expect(screen.getByText('Claude Code runs here. Send to Claude puts your prompt on the line below, and you watch what it does.')).toBeTruthy()
  })

  it('does not tell the person to paste a prompt anywhere else: the app is the one place for a prompt', () => {
    show('running', 'ready')
    expect(screen.queryByText(/paste/i)).toBeNull()
    expect(screen.queryByText(/VS Code/)).toBeNull()
  })
})

describe('the panel as Claude Code or the terminal', () => {
  const modes = () => within(screen.getByRole('group', { name: 'What the panel runs' }))

  it('offers Claude Code and the terminal, with Claude Code pressed', () => {
    show('running', 'ready')
    expect(modes().getByRole('button', { name: 'Claude Code' }).getAttribute('aria-pressed')).toBe('true')
    expect(modes().getByRole('button', { name: 'Terminal' }).getAttribute('aria-pressed')).toBe('false')
  })

  it('switches to the terminal on a click, which stops one and starts the other', () => {
    const switchTo = vi.spyOn(terminal, 'switchTo').mockResolvedValue(undefined)
    show('running', 'ready')
    fireEvent.click(modes().getByRole('button', { name: 'Terminal' }))
    expect(switchTo).toHaveBeenCalledWith('shell')
    fireEvent.click(modes().getByRole('button', { name: 'Claude Code' }))
    expect(switchTo).toHaveBeenLastCalledWith('claude')
  })

  it('says what the terminal is, in its header, its note and its restart button, and says nothing of Claude Code', () => {
    terminal.mode.set('shell')
    show('running')
    const panel = screen.getByRole('region', { name: 'Terminal' })
    expect(within(panel).getByRole('heading', { name: /Terminal\s*· in your DevPod/ })).toBeTruthy()
    expect(within(panel).getByRole('status').textContent).toBe('Terminal is ready')
    expect(within(panel).getByRole('button', { name: 'Restart terminal' })).toBeTruthy()
    expect(within(panel).getByText(/Your own shell, in the repo folder/)).toBeTruthy()
    expect(within(panel).getByRole('button', { name: 'Terminal' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('says the terminal is starting, has stopped, or did not start', () => {
    terminal.mode.set('shell')
    show('starting')
    expect(header().textContent).toBe('Starting the terminal…')
    cleanup()
    show('exited')
    expect(header().textContent).toBe('The terminal has stopped: press Restart terminal')
    cleanup()
    show('error')
    expect(header().textContent).toBe('The terminal did not start: press Restart terminal')
  })

  it('restarts the terminal in its own mode', () => {
    const restart = vi.spyOn(terminal, 'restart').mockResolvedValue(undefined)
    terminal.mode.set('shell')
    show('running')
    fireEvent.click(screen.getByRole('button', { name: 'Restart terminal' }))
    expect(restart).toHaveBeenCalledTimes(1)
  })
})

describe('the panel in the page', () => {
  it('is not docked: it has no bar to drag and no height of its own, so the page decides where it sits', () => {
    show('running', 'ready')
    expect(screen.queryByRole('separator')).toBeNull()
    expect(document.querySelector('.claude-body')!.hasAttribute('style')).toBe(false)
  })

  it('tells the terminal whether the panel is showing, so that it takes the keyboard when it is', () => {
    show('running', 'ready', true)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    cleanup()
    show('running', 'ready', false)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('false')
  })

  it('tells the terminal to stay quiet when the panel shows from the start, so that it does not take the keyboard on arrival', () => {
    show('running', 'ready', true, true)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('true')
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
  })

  it('lets the terminal take the keyboard when it shows, unless the panel says quiet', () => {
    show('running', 'ready', true)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('false')
    cleanup()
    show('running', 'ready', true, false)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('false')
  })
})
