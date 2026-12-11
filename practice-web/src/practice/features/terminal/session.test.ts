import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../../shared/api/errors'
import type { TerminalPage, TerminalStatus } from '../../../shared/api/types'
import { ClaudeWatch } from './watch'
import { MODE_KEY, TerminalSession, UNAVAILABLE_TEXT } from './session'

const status = (patch: Partial<TerminalStatus> = {}): TerminalStatus => ({ available: true, running: true, exit_code: null, command: 'claude', ...patch })
const page = (chunks: TerminalPage['chunks'], patch: Partial<TerminalPage> = {}): TerminalPage => ({ ...status(), chunks, next: chunks.length ? chunks[chunks.length - 1]!.seq + 1 : 0, ...patch })

function setup(replay: TerminalPage = page([])) {
  const backend = {
    terminal: vi.fn(async (_after: number) => replay),
    startTerminal: vi.fn(async (_cols: number, _rows: number) => status()),
    terminalInput: vi.fn(async (_data: string) => ({ ok: true })),
    resizeTerminal: vi.fn(async (_cols: number, _rows: number) => ({ ok: true })),
    stopTerminal: vi.fn(async () => status({ running: false })),
  }
  const written: string[] = []
  const screen = { write: (data: string) => written.push(data), reset: () => written.splice(0) }
  const session = new TerminalSession(backend)
  return { backend, session, screen, written }
}

const settle = () => vi.advanceTimersByTimeAsync(0)

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('the terminal session', () => {
  it('starts the shell with the fitted size, then replays what the server kept', async () => {
    const { backend, session, screen, written } = setup(page([{ seq: 0, data: 'one ' }, { seq: 1, data: 'two' }]))
    session.attach(screen, 120, 30)
    await settle()
    expect(backend.startTerminal).toHaveBeenCalledWith(120, 30, 'claude')
    expect(backend.terminal).toHaveBeenCalledWith(0)
    expect(written.join('')).toBe('one two')
    expect(session.state.get().phase).toBe('running')
    session.detach()
  })

  it('never shows a chunk twice: live events with a seq already shown are skipped, and early ones wait for the replay', async () => {
    const { session, screen, written } = setup(page([{ seq: 0, data: 'a' }, { seq: 1, data: 'b' }]))
    session.attach(screen, 80, 24)
    session.event({ seq: 1, data: 'b' }) // arrives before the replay is in
    session.event({ seq: 2, data: 'c' })
    await settle()
    session.event({ seq: 2, data: 'c' }) // a second copy of the same chunk
    session.event({ seq: 3, data: 'd' })
    expect(written.join('')).toBe('abcd')
    session.detach()
  })

  it('says the terminal needs macOS or Linux when the server answers 501', async () => {
    const { backend, session, screen } = setup()
    backend.startTerminal.mockRejectedValueOnce(new ApiError(501, 'terminal_unavailable', UNAVAILABLE_TEXT))
    session.attach(screen, 80, 24)
    await settle()
    expect(session.state.get()).toMatchObject({ phase: 'unavailable', message: UNAVAILABLE_TEXT })
    session.send('ignored')
    session.detach()
  })

  it('says it too when the answer is available: false', async () => {
    const { backend, session, screen } = setup(page([], { available: false, running: false }))
    backend.startTerminal.mockResolvedValueOnce(status({ available: false, running: false }))
    session.attach(screen, 80, 24)
    await settle()
    expect(session.state.get().phase).toBe('unavailable')
    session.detach()
  })

  it('shows the shell as ended, with its exit code, when the stream says so', async () => {
    const { session, screen } = setup(page([{ seq: 0, data: 'bye' }]))
    session.attach(screen, 80, 24)
    await settle()
    session.event({ seq: 1, data: '', exited: 3 })
    expect(session.state.get()).toMatchObject({ phase: 'exited', exitCode: 3 })
    session.detach()
  })

  it('sends the size once the window settles, and only when it changed', async () => {
    const { backend, session, screen } = setup()
    session.attach(screen, 80, 24)
    await settle()
    session.resize(80, 24)
    session.resize(100, 30)
    session.resize(110, 32)
    await vi.advanceTimersByTimeAsync(200)
    expect(backend.resizeTerminal).toHaveBeenCalledTimes(1)
    expect(backend.resizeTerminal).toHaveBeenCalledWith(110, 32)
    session.detach()
  })

  it('restarts by stopping the shell, then starting a new one and replaying from the start', async () => {
    const { backend, session, screen, written } = setup(page([{ seq: 5, data: 'new shell' }]))
    session.attach(screen, 80, 24)
    await settle()
    session.event({ seq: 6, data: ' old tail' })
    const order: string[] = []
    backend.stopTerminal.mockImplementationOnce(async () => { order.push('stop'); return status({ running: false }) })
    backend.startTerminal.mockImplementationOnce(async () => { order.push('start'); return status() })
    await session.restart()
    await settle()
    expect(order).toEqual(['stop', 'start'])
    expect(backend.terminal).toHaveBeenLastCalledWith(0)
    expect(written.join('')).toBe('new shell')
    session.detach()
  })

  it('asks for what it missed when the stream comes back', async () => {
    const { backend, session, screen, written } = setup(page([{ seq: 0, data: 'a' }]))
    session.attach(screen, 80, 24)
    await settle()
    backend.terminal.mockResolvedValueOnce(page([{ seq: 1, data: 'b' }, { seq: 2, data: 'c' }]))
    await session.catchUp()
    expect(backend.terminal).toHaveBeenLastCalledWith(1)
    expect(written.join('')).toBe('abc')
    session.detach()
  })
})

describe('the terminal session as Claude Code or the shell', () => {
  const claudePage = (patch: Partial<TerminalPage> = {}) => page([{ seq: 0, data: 'Claude Code' }], { command: 'claude', pid: 5, started_at: '2026-11-30T07:00:00Z', ...patch })
  const shellPage = (patch: Partial<TerminalPage> = {}) => page([{ seq: 0, data: '(base) ➜  premarket-agent ' }], { command: null, pid: 6, started_at: '2026-11-30T07:00:00Z', ...patch })

  function running(replay: TerminalPage = claudePage(), mode: 'claude' | 'shell' = 'claude') {
    const base = setup(replay)
    const watch = new ClaudeWatch()
    const session = new TerminalSession(base.backend, watch, mode)
    let text = ''
    const screen = { write: (data: string) => base.written.push(data), reset: () => base.written.splice(0), text: () => text }
    return { ...base, session, screen, watch, show: (next: string) => { text = next } }
  }

  beforeEach(() => localStorage.clear())

  it('starts Claude Code by name, and types nothing into it', async () => {
    const { backend, session, screen, watch } = running()
    session.attach(screen, 100, 30)
    await settle()
    expect(backend.startTerminal).toHaveBeenCalledWith(100, 30, 'claude')
    expect(watch.status.get()).toBe('starting')
    await vi.advanceTimersByTimeAsync(6000)
    expect(backend.terminalInput).not.toHaveBeenCalled()
    session.detach()
  })

  it('starts the own shell, with no command, when that is the mode', async () => {
    const { backend, session, screen, watch } = running(shellPage(), 'shell')
    session.attach(screen, 100, 30)
    await settle()
    expect(backend.startTerminal).toHaveBeenCalledWith(100, 30, undefined)
    expect(session.mode.get()).toBe('shell')
    await vi.advanceTimersByTimeAsync(3000)
    expect(watch.status.get()).toBe('starting')   // the shell is not read for Claude Code
    session.detach()
  })

  it('shows a terminal that runs already as it is, whichever page started it', async () => {
    const shell = running(shellPage(), 'claude')
    shell.session.attach(shell.screen, 80, 24)
    await settle()
    expect(shell.session.mode.get()).toBe('shell')
    shell.session.detach()
    const claude = running(claudePage(), 'shell')
    claude.session.attach(claude.screen, 80, 24)
    await settle()
    expect(claude.session.mode.get()).toBe('claude')
    expect(localStorage.getItem(MODE_KEY)).toBeNull()
    claude.session.detach()
  })

  it('reads the screen for the status: ready, then not signed in, then ready again', async () => {
    const { session, screen, watch, show } = running()
    session.attach(screen, 80, 24)
    await settle()
    show('Claude Code v2.1.98\n? for shortcuts')
    session.event({ seq: 1, data: 'frame' })
    await vi.advanceTimersByTimeAsync(300)
    expect(watch.status.get()).toBe('ready')
    show('Not logged in · Run /login\n? for shortcuts')
    session.event({ seq: 2, data: 'frame' })
    await vi.advanceTimersByTimeAsync(300)
    expect(watch.status.get()).toBe('login')
    show('? for shortcuts')
    session.event({ seq: 3, data: 'frame' })
    await vi.advanceTimersByTimeAsync(300)
    expect(watch.status.get()).toBe('ready')
    session.detach()
  })

  it('says Claude Code has stopped when its terminal ends, with the exit code, and not for the shell', async () => {
    const { session, screen, watch } = running()
    session.attach(screen, 80, 24)
    await settle()
    session.event({ seq: 1, data: '', exited: 0 })
    expect(watch.status.get()).toBe('stopped')
    expect(session.state.get()).toMatchObject({ phase: 'exited', exitCode: 0 })
    session.detach()
    const shell = running(shellPage(), 'shell')
    shell.session.attach(shell.screen, 80, 24)
    await settle()
    shell.session.event({ seq: 1, data: '', exited: 0 })
    expect(shell.watch.status.get()).toBe('starting')
    shell.session.detach()
  })

  it('says Claude Code is missing when the server has no claude to run', async () => {
    const { backend, session, screen, watch } = running()
    backend.startTerminal.mockRejectedValueOnce(new ApiError(503, 'command_not_found', 'Claude Code is not installed on this machine. Ask the facilitator.'))
    session.attach(screen, 80, 24)
    await settle()
    expect(watch.status.get()).toBe('missing')
    expect(session.state.get()).toMatchObject({ phase: 'error', message: expect.stringContaining('Ask the facilitator') })
    session.detach()
  })

  it('switches to the shell and back by stopping the one that runs and starting the other, and remembers the choice', async () => {
    const { backend, session, screen } = running()
    session.attach(screen, 80, 24)
    await settle()
    backend.terminal.mockResolvedValue(shellPage())
    await session.switchTo('shell')
    await settle()
    expect(backend.stopTerminal).toHaveBeenCalledTimes(1)
    expect(backend.startTerminal).toHaveBeenLastCalledWith(80, 24, undefined)
    expect(session.mode.get()).toBe('shell')
    expect(localStorage.getItem(MODE_KEY)).toBe('shell')
    backend.terminal.mockResolvedValue(claudePage())
    await session.switchTo('claude')
    await settle()
    expect(backend.startTerminal).toHaveBeenLastCalledWith(80, 24, 'claude')
    expect(localStorage.getItem(MODE_KEY)).toBe('claude')
    await session.switchTo('claude')   // already there: nothing is stopped
    expect(backend.stopTerminal).toHaveBeenCalledTimes(2)
    session.detach()
  })

  it('restarts what runs, in the same mode', async () => {
    const { backend, session, screen } = running(shellPage(), 'shell')
    session.attach(screen, 80, 24)
    await settle()
    await session.restart()
    await settle()
    expect(backend.stopTerminal).toHaveBeenCalledTimes(1)
    expect(backend.startTerminal).toHaveBeenLastCalledWith(80, 24, undefined)
    session.detach()
  })
})

describe('the screen the session reads and moves the keyboard into', () => {
  it('gives the text of the screen that is attached, as it stands when asked', async () => {
    const { session, written } = setup()
    let text = 'Claude Code v2.1.98\n? for shortcuts'
    session.attach({ write: (data: string) => written.push(data), reset: () => written.splice(0), text: () => text }, 80, 24)
    await settle()
    expect(session.screenText()).toBe('Claude Code v2.1.98\n? for shortcuts')
    text = 'Do you want to proceed?\n1. Yes'
    expect(session.screenText()).toBe('Do you want to proceed?\n1. Yes')
    session.detach()
  })

  it('gives nothing when no screen is attached, before the page attaches one and after it is gone', async () => {
    const { session, screen } = setup()
    expect(session.screenText()).toBe('')
    session.attach({ ...screen, text: () => 'something on screen' }, 80, 24)
    await settle()
    expect(session.screenText()).toBe('something on screen')
    session.detach()
    expect(session.screenText()).toBe('')
  })

  it('gives nothing when the screen cannot say what it shows', async () => {
    const { session, screen } = setup()
    session.attach(screen, 80, 24)
    await settle()
    expect(session.screenText()).toBe('')
    session.detach()
  })

  it('moves the keyboard into the screen that is attached', async () => {
    const { session, screen } = setup()
    const focus = vi.fn()
    session.attach({ ...screen, focus }, 80, 24)
    await settle()
    session.focus()
    expect(focus).toHaveBeenCalledTimes(1)
    session.detach()
  })

  it('does nothing to move the keyboard when no screen is attached, or when the screen cannot take it', async () => {
    const { session, screen } = setup()
    expect(() => session.focus()).not.toThrow()
    session.attach(screen, 80, 24)
    await settle()
    expect(() => session.focus()).not.toThrow()
    const focus = vi.fn()
    session.detach()
    session.attach({ ...screen, focus }, 80, 24)
    await settle()
    session.detach()
    session.focus()
    expect(focus).not.toHaveBeenCalled()
  })
})
