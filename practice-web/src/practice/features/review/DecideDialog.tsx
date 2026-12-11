import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { ApiError, plainMessage } from '../../../shared/api/errors'
import type { IconName } from '../../../shared/ui/Icon'
import { Button, Dialog, Notice } from '../../../shared/ui/ui'
import { validateApprover } from '../../../shared/lib/validation'
import { lastName, rememberName } from '../../state/name'
import { reloadRun } from '../../state/live'

interface Props {
  scenario: string
  /** What is being decided on. The dialog is open while this is set, and starts empty each time it changes. */
  target: object | null
  title: string
  /** The words on the button that records the decision. */
  action: string
  tone: 'primary' | 'danger'
  icon: IconName
  /** The note box. `required` is the sentence shown when it is left empty. */
  ask: { label: string; placeholder: string; required?: string }
  /** Sends the decision. When the server refuses, it throws and the dialog shows what the server said. */
  send: (by: string, note: string) => Promise<unknown>
  onClose: () => void
  /** What the person reads before deciding. */
  children: ReactNode
}

/** Where a person reads what they decide on, confirms their name and decides. The name starts as the last one typed in this session, and can be changed. */
export function DecideDialog({ scenario, target, title, action, tone, icon, ask, send, onClose, children }: Props) {
  const [name, setName] = useState(lastName)
  const [note, setNote] = useState('')
  const [touched, setTouched] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const nameRef = useRef<HTMLInputElement>(null)
  const id = useId()

  // Every time the dialog opens it starts with the name typed last and an empty note, with the cursor in the name box.
  useEffect(() => {
    if (!target) return
    setName(lastName())
    setNote('')
    setTouched(false)
    setError(null)
    setBusy(false)
    const t = setTimeout(() => nameRef.current?.focus(), 30)
    return () => clearTimeout(t)
  }, [target])

  const problem = validateApprover(name) ?? (ask.required && !note.trim() ? ask.required : null)

  const submit = async () => {
    setTouched(true)
    if (!target || problem || busy) return
    setBusy(true)
    setError(null)
    try {
      await send(name.trim(), note.trim())
      rememberName(name.trim())   // the other forms start with it, so it is typed once
      await reloadRun(scenario)
      onClose()
    } catch (e) {
      // A 409 means what is on screen is out of date. Fetch it again, so the reasons and the new text show.
      if (e instanceof ApiError && e.status === 409) void reloadRun(scenario)
      setError(plainMessage(e))
      setBusy(false)
    }
  }

  return (
    <Dialog
      open={target !== null}
      onClose={onClose}
      title={title}
      width={720}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant={tone} icon={icon} busy={busy} onClick={() => void submit()}>{action}</Button>
        </>
      }
    >
      {target && (
        <>
          {children}
          <div className="field">
            <label htmlFor={`${id}-name`}>Your name</label>
            <input
              ref={nameRef}
              id={`${id}-name`}
              className="input"
              autoComplete="off"
              value={name}
              placeholder="First and last name"
              aria-invalid={touched && Boolean(validateApprover(name))}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-note`}>{ask.label}</label>
            <textarea id={`${id}-note`} className="textarea" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder={ask.placeholder} />
          </div>
          {touched && problem && <p className="error-text" role="alert">{problem}</p>}
          {error && <Notice tone="danger">{error}</Notice>}
        </>
      )}
    </Dialog>
  )
}
