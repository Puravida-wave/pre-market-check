import { useEffect, useId, useRef, type ReactNode } from 'react'
import { SAY_WHO } from './askWords'
import type { Named } from './useNamedForm'
import { WhoBody } from './WhoBody'

/**
 * The form that asks for a name, with the form where a person says who they are standing in its place when the person asks for it. The form is kept
 * under it, hidden, with what was typed in it, and comes back as it was when the person is done or cancels. It is the form's own place in the dialog it
 * stands in, never a second dialog; the keyboard goes into the form of who you are, and `NameAsk` takes it back to the box of the name.
 */
export function NamedForm({ named, children }: { named: Named; children: ReactNode }) {
  const step = useRef<HTMLElement>(null)
  const heading = useId()
  const { saying, back } = named
  useEffect(() => {
    if (saying !== null) (step.current?.querySelector('input') ?? step.current)?.focus()
  }, [saying])
  return (
    <>
      <div hidden={saying !== null}>{children}</div>
      {saying !== null && (
        <section ref={step} tabIndex={-1} aria-labelledby={heading}>
          <h3 id={heading} className="mini-h">{SAY_WHO}</h3>
          <WhoBody start={saying} onClose={back} />
        </section>
      )}
    </>
  )
}
