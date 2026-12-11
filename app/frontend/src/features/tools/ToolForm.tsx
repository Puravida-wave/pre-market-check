import { validateApprover } from '@shared/lib/validation'
import { Button } from '@shared/ui/ui'
import { useState, type ReactNode } from 'react'
import { NameAsk } from '../who/NameAsk'
import { NamedForm } from '../who/NamedForm'
import { useNameAsked } from '../who/useNameAsked'
import { useNamedForm } from '../who/useNamedForm'
import { useWho } from '../who/useWho'
import './tools.css'

export interface ToolFormProps {
  /** The words of the one main button. */
  action: string
  /** Danger for a tool that throws something away. */
  tone?: 'primary' | 'danger'
  onClose: () => void
  /** Starts the tool under the name given. The tool says what the server answered, in the line under the strip. */
  start: (by: string) => void
  /** What the tool does, in words, and any field of its own. */
  children: ReactNode
}

/**
 * What the dialog of a tool asks: the name it runs under, the name said last until a person changes it, with what the desk says of that name, then one
 * main button and Cancel. It is drawn fresh each time the dialog opens, so it starts from the name said last.
 */
export function ToolForm({ action, tone = 'primary', onClose, start, children }: ToolFormProps) {
  const { setName } = useWho()
  const named = useNamedForm()
  const { by, setBy } = useNameAsked(named.returns)
  const [tried, setTried] = useState(false)
  const problem = validateApprover(by)
  const go = () => {
    setTried(true)
    if (problem !== null) return
    setName(by.trim())
    onClose()
    start(by.trim())
  }
  return (
    <NamedForm named={named}>
      <form className="dx-tool-form" onSubmit={(event) => { event.preventDefault(); go() }}>
        {children}
        <NameAsk named={named} value={by} onChange={setBy} invalid={tried && problem !== null} />
        {tried && problem !== null && <p className="error-text" role="alert">{problem}</p>}
        <div className="row">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant={tone}>{action}</Button>
        </div>
      </form>
    </NamedForm>
  )
}
