import type { AgentStatus } from '../../shared/api/types'
import { durationText } from '../../shared/lib/format'
import { scrubPaths } from '../../shared/lib/paths'

interface AgentFailure {
  /** What happened, in a few words. */
  headline: string
  /** The last line the agent printed, or that it printed nothing. */
  lastLine: string
  /** What to do next, in desk words. */
  fix: string
  exitCode: number
}

const SIGNED_OUT = /not logged in|please run \/login/i

/** A run that ended in under this many seconds never got started. */
const INSTANT_SECONDS = 2

const SIGN_IN = "Claude Code isn't signed in on this machine. In a terminal, run `claude`, type /login, then press Start again."
const ASK = 'Ask the facilitator to look at it, and show them the line above. Then press Start again.'

/** The last attempt to run the agent on this day ended in an error. Null while it works, when it ended well, and before any attempt. */
export function agentFailure(agent: AgentStatus | null, day: string): AgentFailure | null {
  if (!agent || agent.running || agent.scenario !== day || typeof agent.exit_code !== 'number' || agent.exit_code === 0) return null
  const line = scrubPaths(agent.last_text ?? '').split('\n').map((l) => l.trim()).filter(Boolean).pop() ?? ''
  const instant = (agent.duration_s ?? 0) < INSTANT_SECONDS
  return {
    headline: instant ? 'The agents could not start' : `The agents stopped after ${durationText(agent.duration_s)}`,
    lastLine: line || 'It printed nothing.',
    fix: SIGNED_OUT.test(line) ? SIGN_IN : ASK,
    exitCode: agent.exit_code,
  }
}
