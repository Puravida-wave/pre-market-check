import type { UseQueryResult } from '@tanstack/react-query'
import { Button } from '@shared/ui/ui'
import { useRef, useState } from 'react'
import { AllowedLines } from './AllowedLines'
import { EarlierLines } from './EarlierLines'
import { LinePrompt } from './LinePrompt'
import { SessionLines } from './SessionLines'
import { TerminalNotes } from './TerminalNotes'
import type { Session } from './useSession'
import type { Terminal } from './types'
import './terminal.css'

/** The strip beside the Terminal's title, in the contract's words. */
const READ_ONLY = 'Read-only. Same guard as the agents: no approving, sending or changing limits. Every command is logged.'

interface TerminalDockProps {
  terminal: UseQueryResult<Terminal>
  session: Session
  onHide: () => void
  /** Close ends the session: its lines are gone from the panel, and stay in the desk log. */
  onClose: () => void
}

/**
 * The Terminal as a person sees it: a command line, not a shell. Its title bar says what it is, then the lines the guard allows, the lines typed before,
 * the lines of this session, and the prompt. Every line is judged by the guard before it runs. The line on the prompt is held here, so that a line chosen
 * from the allowed ones is put there.
 */
export function TerminalDock({ terminal, session, onHide, onClose }: TerminalDockProps) {
  const [typed, setTyped] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const pick = (line: string) => {
    setTyped(line)
    input.current?.focus()
  }
  return (
    <section className="dx-tm" aria-label="Terminal">
      <header className="dx-tm-bar">
        <h2><span aria-hidden="true">&gt;_</span> Terminal</h2>
        <p>{READ_ONLY}</p>
        <Button small className="dx-tm-btn" onClick={onHide}>Hide</Button>
        <Button small className="dx-tm-btn" onClick={onClose}>Close</Button>
      </header>
      <div className="dx-tm-body">
        <TerminalNotes terminal={terminal} />
        {terminal.data !== undefined && <AllowedLines allowed={terminal.data.allowed} onPick={pick} />}
        {terminal.data !== undefined && terminal.data.history !== null && <EarlierLines history={terminal.data.history} />}
        <SessionLines entries={session.entries} running={session.running} />
        <LinePrompt running={session.running !== null} typed={typed} onTyped={setTyped} input={input} onRun={session.run} />
      </div>
    </section>
  )
}
