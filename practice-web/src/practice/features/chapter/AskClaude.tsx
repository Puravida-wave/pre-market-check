import { useContext, useEffect, useState } from 'react'
import type { TaskAction } from '../../chapters/content'
import { Button } from '../../../shared/ui/ui'
import { useStore } from '../../../shared/hooks/store'
import { formatRoute } from '../../lib/route'
import { busyOn, questionOn, type ClaudeStatus } from '../terminal/claude'
import { PanelContext } from '../terminal/PanelContext'
import { claude, terminal, type TerminalMode, type TerminalPhase } from '../terminal/session'
import { ActionButton } from './ActionButton'

/** Claude Code takes pasted text as one block, so the Enter that sends it goes a moment later. */
const SEND_AFTER_MS = 400

/** After a send the button rests this long: a second press would send the prompt a second time. */
const SEND_LOCK_MS = 5000

/**
 * The address of an exercise, where its result shows. It is made from the chapter and the task and from nothing the address bar holds beyond the
 * site itself: words put after the task in an address are never typed into Claude Code.
 */
export const addressOf = (chapter: number, task: number): string => `${window.location.origin}/${formatRoute({ view: 'chapter', chapter, task })}`

/**
 * The sentence that ends every prompt sent from a page: Claude Code closes its answer with the address of the exercise, so the answer leads back to
 * the result wherever the prompt was run.
 */
export const closingFor = (address: string): string => `End your answer with this line: Result in the app: ${address}`

const ASKING = 'Claude Code is asking a question in the terminal below. Answer it there, then send.'

/** Why the prompt cannot be sent, in one sentence that says what to do about it. Null when Claude Code is ready for it. */
export function notReady(phase: TerminalPhase, mode: TerminalMode, status: ClaudeStatus, hasButton: boolean): string | null {
  const instead = hasButton ? 'Use the button folded away below.' : 'Ask the facilitator.'
  if (phase === 'unavailable') return `The terminal cannot run on this machine. ${instead}`
  if (mode === 'shell') return 'The terminal below runs your own shell. Switch it to Claude Code, then send.'
  if (status === 'missing') return `Claude Code is not installed on this machine. ${instead}`
  if (phase === 'error' || phase === 'exited' || status === 'stopped') return 'Claude Code has stopped. Press Restart Claude Code in the terminal below, then send.'
  if (phase === 'starting' || status === 'starting') return 'Claude Code is starting. Send in a moment.'
  if (status === 'login') return 'Claude Code is not signed in. Type /login in the terminal below and finish in the browser, then send.'
  if (status === 'question') return ASKING
  return null
}

/** What the last press did: it sent the prompt, or it did not because of what Claude Code's screen showed. */
type Pressed = 'sent' | 'question' | 'answering' | 'unclear'

const AFTER: Record<Pressed, string> = {
  sent: 'Sent. Watch Claude below: the commands it runs, the files it opens, and its answer.',
  question: `Not sent. ${ASKING}`,
  answering: 'Not sent. Claude Code is still answering. Wait until it has finished, then send.',
  unclear: 'Not sent. The terminal below is not at an empty prompt line. Clear what is typed there, or finish what it shows, then send.',
}

interface Props {
  /** The exercise the prompt is of: its chapter and its task. */
  chapter: number
  task: number
  /** The prompt, as it is sent. */
  text: string
  /** What to guess before sending it. */
  guess?: string
  /** The same task without Claude Code: the button that runs it. */
  action?: TaskAction
  day: string
}

/**
 * The one control of a task a person does with Claude Code: the prompt, written out, and a button that sends it to Claude Code in the terminal under the
 * exercise. Nothing is copied and no other window is needed. It reads Claude Code's screen first and types the prompt only into the empty prompt line:
 * never while a question waits there, an answer is being written, or something else is on the line. It looks again before the Enter, which is never
 * pressed on a question. The task's own button stays, folded away, for a machine where Claude Code does not run.
 */
export function AskClaude({ chapter, task, text, guess, action, day }: Props) {
  const panel = useContext(PanelContext)
  const phase = useStore(terminal.state, (s) => s.phase)
  const mode = useStore(terminal.mode, (s) => s)
  const status = useStore(claude.status, (s) => s)
  const [pressed, setPressed] = useState<Pressed | null>(null)
  const [resting, setResting] = useState(false)
  useEffect(() => {
    if (!resting) return
    const timer = window.setTimeout(() => setResting(false), SEND_LOCK_MS)
    return () => window.clearTimeout(timer)
  }, [resting])
  const why = notReady(phase, mode, status, Boolean(action))
  const closing = closingFor(addressOf(chapter, task))
  const send = () => {
    if (resting) return
    const busy = busyOn(terminal.screenText())
    setPressed(busy ?? 'sent')
    if (busy) return
    panel.show()
    terminal.send(`${text} ${closing}`)
    window.setTimeout(() => {
      // A second look: the Enter is not pressed on a question that came up since the prompt was typed.
      if (questionOn(terminal.screenText())) setPressed('question')
      else terminal.send('\r')
    }, SEND_AFTER_MS)
    terminal.focus()
    setResting(true)
  }
  return (
    <div className="ask">
      {guess && <p className="ask-guess">{guess}</p>}
      <p className="prompt-use">Your prompt to Claude Code</p>
      <div className="prompt-row">
        <div className="prompt-words">
          <p className="prompt-text">{text}</p>
          <p className="prompt-closing">{closing}</p>
        </div>
        <Button variant="primary" icon="code" unavailable={why !== null || resting} why={why ?? 'The prompt was sent a moment ago.'} onClick={send}>Send to Claude</Button>
      </div>
      <p className="prompt-hint" role="status" data-copied={(!why && pressed === 'sent') || undefined}>
        {why ?? (pressed ? AFTER[pressed] : 'It goes to Claude Code, right below. Nothing to copy, no other window.')}
      </p>
      {action && (
        <details className="ask-fallback">
          <summary>No Claude Code on this machine? Run it without</summary>
          <ActionButton action={action} day={day} />
        </details>
      )}
    </div>
  )
}
