import type { Api } from './client'
import type { ActivityEvent, AgentStatus, ChangeEvent, TerminalEvent } from './types'

export type ConnectionKind = 'connecting' | 'live' | 'polling' | 'offline'

interface LiveHooks {
  onStatus(kind: ConnectionKind): void
  onChange(event: ChangeEvent): void
  onActivity(event: ActivityEvent): void
  onAgent(status: AgentStatus): void
  onTerminal(event: TerminalEvent): void
  /** The app was put back to its start, from this page or another one. */
  onReset(): void
  /** One round of the 2 second fallback: look at the run, the activity, the agent and the terminal again. Throws when the server is gone. */
  poll(): Promise<void>
  /** The stream just opened. Catch up on anything missed while it was down. */
  resync(): Promise<void>
}

const POLL_MS = 2000
const BACKOFF_FIRST_MS = 1000
const BACKOFF_MAX_MS = 15000

/** 1 s, 2 s, 4 s, 8 s, then 15 s, with a little jitter so a restart does not make every tab knock at once. */
export function backoffMs(attempt: number, random: () => number = Math.random): number {
  const base = Math.min(BACKOFF_MAX_MS, BACKOFF_FIRST_MS * 2 ** Math.max(0, attempt))
  const jitter = 0.85 + random() * 0.3
  return Math.round(Math.min(BACKOFF_MAX_MS, base * jitter))
}

/**
 * Keeps the screens current. It listens to the server's event stream. When the stream fails it polls every
 * 2 seconds, and it keeps trying to bring the stream back with a growing wait between tries.
 */
export class LiveConnection {
  private handle: { close(): void } | null = null
  private retryTimer: ReturnType<typeof setTimeout> | null = null
  private pollTimer: ReturnType<typeof setInterval> | null = null
  private attempt = 0
  private stopped = true
  private kind: ConnectionKind = 'connecting'

  constructor(private readonly api: Api, private readonly hooks: LiveHooks) {}

  start(): void {
    if (!this.stopped) return
    this.stopped = false
    this.connect()
  }

  stop(): void {
    this.stopped = true
    this.handle?.close()
    this.handle = null
    this.clearTimers()
  }

  private setKind(kind: ConnectionKind): void {
    this.kind = kind
    this.hooks.onStatus(kind)
  }

  private connect(): void {
    if (this.stopped) return
    this.setKind(this.pollTimer ? 'polling' : 'connecting')
    this.handle?.close()
    this.handle = this.api.openEvents({
      onOpen: () => {
        this.attempt = 0
        this.clearTimers()
        this.setKind('live')
        void this.hooks.resync().catch(() => undefined)
      },
      onError: () => this.streamDown(),
      onChange: this.hooks.onChange,
      onActivity: this.hooks.onActivity,
      onAgent: this.hooks.onAgent,
      onTerminal: this.hooks.onTerminal,
      onReset: this.hooks.onReset,
    })
  }

  private streamDown(): void {
    if (this.stopped) return
    this.handle?.close()
    this.handle = null
    this.startPolling()
    if (this.kind === 'live' || this.kind === 'connecting') this.setKind('polling')
    if (this.retryTimer) clearTimeout(this.retryTimer)
    this.retryTimer = setTimeout(() => this.connect(), backoffMs(this.attempt++))
  }

  private startPolling(): void {
    if (this.pollTimer) return
    const tick = async () => {
      try {
        await this.hooks.poll()
        if (this.kind === 'offline') this.setKind('polling')
      } catch {
        this.setKind('offline')
      }
    }
    void tick()
    this.pollTimer = setInterval(() => void tick(), POLL_MS)
  }

  private clearTimers(): void {
    if (this.retryTimer) clearTimeout(this.retryTimer)
    if (this.pollTimer) clearInterval(this.pollTimer)
    this.retryTimer = null
    this.pollTimer = null
  }
}
