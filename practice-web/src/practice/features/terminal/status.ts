import { CLAUDE_TEXT, type ClaudeStatus } from './claude'
import type { TerminalMode, TerminalPhase } from './session'

type Tone = 'ok' | 'wait' | 'stop'

/** What the header says, and how it looks: from where the program stands, and for Claude Code from what its screen shows. Nothing where there is no terminal to say it about. */
export function headerStatus(phase: TerminalPhase, mode: TerminalMode, status: ClaudeStatus): { text: string; tone: Tone } | null {
  if (phase === 'unavailable') return null
  if (mode === 'shell') {
    switch (phase) {
      case 'error': return { text: 'The terminal did not start: press Restart terminal', tone: 'stop' }
      case 'exited': return { text: 'The terminal has stopped: press Restart terminal', tone: 'stop' }
      case 'starting': return { text: 'Starting the terminal…', tone: 'wait' }
      default: return { text: 'Terminal is ready', tone: 'ok' }
    }
  }
  switch (phase) {
    case 'error': return status === 'missing' ? { text: CLAUDE_TEXT.missing, tone: 'stop' } : { text: 'Claude Code did not start: press Restart Claude Code', tone: 'stop' }
    case 'exited': return { text: CLAUDE_TEXT.stopped, tone: 'stop' }
    case 'starting': return { text: CLAUDE_TEXT.starting, tone: 'wait' }
    default: return { text: CLAUDE_TEXT[status], tone: status === 'ready' ? 'ok' : status === 'missing' || status === 'stopped' ? 'stop' : 'wait' }
  }
}

/** Who is in the terminal and how it is doing, in a few words for the button that names it: "Claude Code ready", "Claude Code not signed in", "unavailable". */
export function statusWords(phase: TerminalPhase, mode: TerminalMode, status: ClaudeStatus): string {
  if (phase === 'unavailable') return 'unavailable'
  const who = mode === 'claude' ? 'Claude Code' : 'your own shell'
  if (phase === 'error') return mode === 'claude' && status === 'missing' ? 'Claude Code not installed' : `${who} did not start`
  if (phase === 'exited') return `${who} stopped`
  if (phase === 'starting') return `${who} starting`
  if (mode === 'shell') return 'your own shell ready'
  switch (status) {
    case 'ready': return 'Claude Code ready'
    case 'login': return 'Claude Code not signed in'
    case 'question': return 'Claude Code has a question'
    case 'missing': return 'Claude Code not installed'
    case 'stopped': return 'Claude Code stopped'
    case 'starting': return 'Claude Code starting'
  }
}
