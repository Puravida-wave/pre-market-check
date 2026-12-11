import { api, type Api } from '../../../shared/api'
import { ApiError, CODE, plainMessage } from '../../../shared/api/errors'
import type { TerminalChunk, TerminalEvent, TerminalPage, TerminalStatus } from '../../../shared/api/types'
import { createStore, type Store } from '../../../shared/hooks/store'
import { keep, stored } from '../../../shared/lib/storage'
import { listenTerminal } from '../../state/live'
import { createInputBatcher } from './inputBatcher'
import { ClaudeWatch } from './watch'

export const UNAVAILABLE_TEXT = 'The terminal needs macOS or Linux. Use your own terminal beside the app.'

/** What the panel runs: Claude Code, which the server starts as the program of the terminal, or the person's own shell. */
export type TerminalMode = 'claude' | 'shell'

export const MODE_KEY = 'pm-terminal-mode'

const modeOf = (status: TerminalStatus): TerminalMode => (status.command === 'claude' ? 'claude' : 'shell')

export type TerminalPhase = 'starting' | 'running' | 'exited' | 'unavailable' | 'error'

export interface TerminalState {
  phase: TerminalPhase
  exitCode: number | null
  message: string | null
}

/** What the session needs from the screen. `text` is what is on the visible screen, which is where Claude Code says how it is. `focus` moves the keyboard into it. */
interface Screen {
  write(data: string): void
  reset(): void
  text?(): string
  focus?(): void
}

type Backend = Pick<Api, 'terminal' | 'startTerminal' | 'terminalInput' | 'resizeTerminal' | 'stopTerminal'>

const RESIZE_MS = 120

function phaseOf(status: TerminalStatus): Pick<TerminalState, 'phase' | 'exitCode'> {
  if (!status.available) return { phase: 'unavailable', exitCode: null }
  return status.running ? { phase: 'running', exitCode: null } : { phase: 'exited', exitCode: status.exit_code }
}

/**
 * The one shell of the app, as the screens see it. It starts the shell, replays what the server kept, follows the
 * live events, and never draws a chunk twice: every chunk has a seq, and anything below `next` is already on screen.
 * The server starts what the panel runs: `claude` by default, so that what a person pastes goes to Claude Code and not to a bare shell, or the
 * person's own shell. It says what it runs, and a terminal that is running already is shown as it is, not replaced.
 */
export class TerminalSession {
  readonly state = createStore<TerminalState>({ phase: 'starting', exitCode: null, message: null })
  readonly mode: Store<TerminalMode>
  private screen: Screen | null = null
  private next = 0
  /** Events that arrive before the replay is in. Null once the replay is done. */
  private early: TerminalEvent[] | null = []
  private opening = 0
  private asking = false
  private size = { cols: 80, rows: 24 }
  private resizeTimer: ReturnType<typeof setTimeout> | null = null
  private unlisten: (() => void) | null = null
  private readonly input = createInputBatcher((data) => this.backend.terminalInput(data).catch((e: unknown) => this.inputFailed(e)))

  constructor(private readonly backend: Backend, private readonly watch: ClaudeWatch | null = null, mode: TerminalMode = 'claude') {
    this.mode = createStore<TerminalMode>(mode)
  }

  // ---- the screen comes and goes with the page ----
  attach(screen: Screen, cols: number, rows: number): void {
    this.screen = screen
    this.unlisten?.()
    this.unlisten = listenTerminal({ event: (e) => this.event(e), catchUp: () => void this.catchUp() })
    this.size = { cols, rows }
    void this.open()
  }

  detach(): void {
    this.unlisten?.()
    this.unlisten = null
    this.screen = null
    this.opening += 1
    this.watch?.stop()
  }

  /** Start the shell (or find it running), then draw what the server kept. */
  private async open(): Promise<void> {
    const mine = ++this.opening
    this.next = 0
    this.early = []
    this.screen?.reset()
    this.watch?.reset()
    this.state.set({ phase: 'starting', exitCode: null, message: null })
    try {
      const started = await this.backend.startTerminal(this.size.cols, this.size.rows, this.mode.get() === 'claude' ? 'claude' : undefined)
      if (started.available === false) throw new ApiError(501, CODE.terminalUnavailable, UNAVAILABLE_TEXT)
      const page = await this.backend.terminal(0)
      if (mine !== this.opening) return
      // A terminal that runs already, from another page, is shown as it is.
      if (page.running) this.mode.set(modeOf(page))
      page.chunks.forEach((chunk) => this.show(chunk))
      this.next = Math.max(this.next, page.next)
      this.state.set({ ...phaseOf(page), message: null })
      const early = this.early ?? []
      this.early = null
      early.forEach((event) => this.event(event))
      this.watchClaude(page)
    } catch (error) {
      if (mine !== this.opening) return
      if (error instanceof ApiError && error.code === CODE.commandNotFound) this.watch?.missing()
      const gone = error instanceof ApiError && error.status === 501
      this.state.set({ phase: gone ? 'unavailable' : 'error', exitCode: null, message: gone ? UNAVAILABLE_TEXT : plainMessage(error) })
    }
  }

  /** Claude Code is read off the screen while it runs, and has ended when its terminal has. */
  private watchClaude(page: TerminalPage): void {
    if (!this.watch || this.state.get().phase === 'unavailable' || modeOf(page) !== 'claude') return
    if (page.running) this.watch.follow(() => this.screen?.text?.() ?? '')
    else this.watch.ended()
  }

  /** Draw a chunk unless it is already there. */
  private show(chunk: TerminalChunk): void {
    if (chunk.seq < this.next) return
    this.next = chunk.seq + 1
    if (chunk.data) {
      this.screen?.write(chunk.data)
      this.watch?.output()
    }
  }

  /** One event from the stream. */
  event(event: TerminalEvent): void {
    if (this.early) {
      this.early.push(event)
      return
    }
    if (event.seq < this.next) return
    this.show(event)
    if (event.exited !== undefined) {
      this.state.set({ phase: 'exited', exitCode: event.exited, message: null })
      if (this.mode.get() === 'claude') this.watch?.ended()
    }
  }

  /** The stream came back, or the fallback ran: ask for what was missed. */
  async catchUp(): Promise<void> {
    if (this.early || this.asking || !this.screen) return
    this.asking = true
    try {
      const page = await this.backend.terminal(this.next)
      if (this.early) return
      page.chunks.forEach((chunk) => this.show(chunk))
      this.next = Math.max(this.next, page.next)
      this.state.patch(phaseOf(page))
      if (!page.running && page.available && this.mode.get() === 'claude') this.watch?.ended()
    } catch {
      // The connection chip already says the server is not there. The next round asks again.
    } finally {
      this.asking = false
    }
  }

  // ---- what the person types ----
  send(data: string): void {
    if (this.state.get().phase === 'running') this.input.push(data)
  }

  /** What is on the visible screen now, or nothing while no screen is attached. */
  screenText(): string {
    return this.screen?.text?.() ?? ''
  }

  /** Move the keyboard into the terminal: what is typed next goes to it. */
  focus(): void {
    this.screen?.focus?.()
  }

  private inputFailed(error: unknown): void {
    if (error instanceof ApiError && error.code === CODE.terminalNotRunning) this.state.set({ phase: 'exited', exitCode: null, message: null })
  }

  resize(cols: number, rows: number): void {
    if (cols === this.size.cols && rows === this.size.rows) return
    this.size = { cols, rows }
    if (this.resizeTimer) clearTimeout(this.resizeTimer)
    this.resizeTimer = setTimeout(() => {
      if (this.state.get().phase === 'running') void this.backend.resizeTerminal(cols, rows).catch(() => undefined)
    }, RESIZE_MS)
  }

  /** Stop the program and everything it started, then start a new one. */
  async restart(): Promise<void> {
    this.opening += 1
    await this.backend.stopTerminal().catch(() => undefined)
    await this.open()
  }

  /** Switch the panel between Claude Code and the person's own shell: the one that runs is stopped, and the other started. Remembered in this browser. */
  async switchTo(mode: TerminalMode): Promise<void> {
    if (mode === this.mode.get()) return
    this.mode.set(mode)
    keep(MODE_KEY, mode)
    await this.restart()
  }
}

/** How Claude Code is doing, and the terminal it runs in. A browser starts with Claude Code unless its person chose the shell. */
export const claude = new ClaudeWatch()
export const terminal = new TerminalSession(api, claude, stored(MODE_KEY) === 'shell' ? 'shell' : 'claude')
