import { scrubPaths } from '../lib/paths'

/** The codes of the errors the app acts on, whether the server sends them or the app raises them: one place, so a code is spelled once. */
export const CODE = {
  terminalUnavailable: 'terminal_unavailable',
  terminalNotRunning: 'terminal_not_running',
  commandNotFound: 'command_not_found',
  guardNotWorking: 'guard_not_working',
  timeout: 'timeout',
  network: 'network',
  badResponse: 'bad_response',
  noToken: 'no_token',
} as const

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

const BY_STATUS: Record<number, string> = {
  400: 'The server did not accept that. Check what you typed and try again.',
  403: 'That is not allowed.',
  404: 'That was not found. It may have been removed.',
  409: 'That clashes with what is on disk now. Reload and try again.',
  503: 'That is not available right now.',
}

export function messageForStatus(status: number): string {
  if (BY_STATUS[status]) return BY_STATUS[status]
  if (status >= 500) return 'The server hit a problem. Try again in a moment.'
  return 'The server sent back something the app did not understand.'
}

/** What a person is told when the agent will not start because its guard does not work on this machine. */
const GUARD_NOT_WORKING = "The guard isn't working on this machine, so the agent won't start. Ask the facilitator."

const TRACE = /Traceback|File "|\bat \S+\.(?:py|js):\d+|^\s+at\s/m

/** A sentence a trader can act on. No stack trace, no absolute path, never empty. */
export function plainMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === CODE.guardNotWorking) return GUARD_NOT_WORKING
    const raw = error.message.trim()
    if (!raw || TRACE.test(raw)) return messageForStatus(error.status)
    return scrubPaths(raw)
  }
  if (error instanceof Error && error.name === 'AbortError') return 'The server took too long to answer. Try again.'
  return 'Something went wrong in the app. Reload the page and try again.'
}
