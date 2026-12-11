import { NameField } from '@shared/components/FormParts'
import { useEffect, useRef } from 'react'
import { AskedName } from './AskedName'
import type { Named } from './useNamedForm'
import './who.css'

interface NameAskProps {
  /** The form's own state of giving its place to the form of who you are. */
  named: Named
  value: string
  onChange: (name: string) => void
  invalid: boolean
}

/**
 * The name a form asks for, the one way every form of the page asks it: the box (the name said last, typed over as the person likes), and under it
 * what the desk says of that name, so that a person learns before pressing the main button that the desk has not saved it. When a person comes back
 * from saying who they are, the keyboard is on the box.
 */
export function NameAsk({ named, value, onChange, invalid }: NameAskProps) {
  const block = useRef<HTMLDivElement>(null)
  const { returns, sayWho } = named
  useEffect(() => {
    if (returns > 0) block.current?.querySelector('input')?.focus()
  }, [returns])
  return (
    <div ref={block} className="dx-name-ask">
      <NameField value={value} onChange={onChange} invalid={invalid} />
      <AskedName by={value} onSayWho={sayWho} />
    </div>
  )
}
