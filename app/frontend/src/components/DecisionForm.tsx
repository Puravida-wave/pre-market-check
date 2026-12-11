import { validateApprover } from '@shared/lib/validation'
import type { IconName } from '@shared/ui/Icon'
import { Button, Notice } from '@shared/ui/ui'
import { useId, useState, type ReactNode } from 'react'
import { NameAsk } from '../features/who/NameAsk'
import { NamedForm } from '../features/who/NamedForm'
import { useNameAsked } from '../features/who/useNameAsked'
import { useNamedForm } from '../features/who/useNamedForm'
import { useWho } from '../features/who/useWho'
import { ON_RECORD } from '../lib/decisionWords'
import type { Deciding } from '../lib/useDecision'

export interface DecisionAsk {
  label: string
  /** The sentence shown when the box is left empty. A box with none is optional. */
  required?: string
  /** The most characters the server keeps: the box stops the typing there, and the server's own sentence still refuses a longer one. */
  most?: number
}

export interface DecisionFormProps {
  action: string
  tone: 'primary' | 'danger'
  icon?: IconName
  /** The note box. Without it the decision takes a name only. */
  ask?: DecisionAsk
  /** What goes on record, said above the name, when it is not a decision on a text: a note says what it keeps. */
  record?: string
  decision: Deciding
  /** What the person reads before deciding. */
  children: ReactNode
}

/**
 * The second step of a decision: what is decided on, your name with what the desk says of it, and a note when one is asked for. Nothing is sent but the
 * decision. The form starts from the name said last. The screen changes only when the server has answered: a refusal is said in the server's own
 * sentence, and what was typed is kept.
 */
export function DecisionForm({ action, tone, icon, ask, record, decision, children }: DecisionFormProps) {
  const { setName } = useWho()
  const named = useNamedForm()
  const { by, setBy } = useNameAsked(named.returns)
  const [note, setNote] = useState('')
  const [tried, setTried] = useState(false)
  const noteId = useId()
  const missingNote = ask?.required && !note.trim() ? ask.required : null
  const problem = validateApprover(by) ?? missingNote

  const decide = async () => {
    setTried(true)
    if (problem !== null || decision.unavailable !== undefined) return
    if (await decision.send(by.trim(), note.trim())) {
      setName(by.trim())
      decision.close()
    }
  }

  return (
    <NamedForm named={named}>
      <form onSubmit={(event) => { event.preventDefault(); void decide() }}>
        {children}
        <Notice tone="warn" icon="lock">{record ?? ON_RECORD}</Notice>
        <NameAsk named={named} value={by} onChange={setBy} invalid={tried && validateApprover(by) !== null} />
        {ask && (
          <div className="field">
            <label htmlFor={noteId}>{ask.label}</label>
            <textarea
              id={noteId}
              className="textarea"
              rows={2}
              maxLength={ask.most}
              value={note}
              aria-invalid={tried && missingNote !== null}
              onChange={(event) => setNote(event.target.value)}
            />
          </div>
        )}
        {decision.unavailable !== undefined && <p className="error-text" role="alert">{decision.unavailable}</p>}
        {tried && problem !== null && <p className="error-text" role="alert">{problem}</p>}
        {decision.refusal !== null && <Notice tone="danger">{decision.refusal}</Notice>}
        <div className="row">
          <Button onClick={decision.close}>Cancel</Button>
          <Button type="submit" variant={tone} icon={icon} busy={decision.sending} unavailable={decision.unavailable !== undefined}>{action}</Button>
        </div>
      </form>
    </NamedForm>
  )
}
