import { createStore } from '../../../shared/hooks/store'
import { type ClaudeStatus, readClaude } from './claude'

const LOOK_MS = 250    // after output, how long before the screen is read: Claude Code draws in many small pieces
const QUIET_MS = 2000  // output has stopped and no sign was found: a screen this version does not name is taken as ready

/**
 * Says how Claude Code is doing, from the screen it draws: ready, not signed in, or asking a question. The server starts `claude` itself, so
 * nothing is typed to start it. The session tells this when the terminal starts, prints, ends, or has no `claude` to run.
 */
export class ClaudeWatch {
  readonly status = createStore<ClaudeStatus>('starting')
  private screen: (() => string) | null = null
  private look: ReturnType<typeof setTimeout> | null = null
  private quiet: ReturnType<typeof setTimeout> | null = null

  /** A new terminal is being started. */
  reset(): void {
    this.stop()
    this.screen = null
    this.status.set('starting')
  }

  /** Claude Code is running. `screenText` is the text on the visible screen. */
  follow(screenText: () => string): void {
    this.screen = screenText
    this.output()
  }

  /** Claude Code printed something. */
  output(): void {
    if (!this.screen) return
    this.soon()
    if (this.quiet) clearTimeout(this.quiet)
    this.quiet = setTimeout(() => {
      this.quiet = null
      if (this.status.get() === 'starting' && this.screen?.().trim()) this.status.set('ready')
    }, QUIET_MS)
  }

  /** Claude Code has ended. */
  ended(): void {
    this.stop()
    this.screen = null
    this.status.set('stopped')
  }

  /** The machine has no `claude` to run. */
  missing(): void {
    this.stop()
    this.screen = null
    this.status.set('missing')
  }

  /** The page closes: no timer may run on. What was found stays. */
  stop(): void {
    for (const timer of [this.look, this.quiet]) if (timer) clearTimeout(timer)
    this.look = this.quiet = null
  }

  /** Read the screen in a moment, once, however much output comes before. */
  private soon(): void {
    if (this.look) return
    this.look = setTimeout(() => {
      this.look = null
      const seen = this.screen ? readClaude(this.screen()) : null
      if (seen) this.status.set(seen)
    }, LOOK_MS)
  }
}
