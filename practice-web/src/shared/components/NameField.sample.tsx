import { useState } from 'react'
import { NameField } from './FormParts'

/** Copy this: the name of the person who decides. It is typed, never filled in for them, and it is marked invalid while it is empty. */
export function NameFieldSample() {
  const [name, setName] = useState('')
  return <NameField value={name} onChange={setName} invalid={name.trim() === ''} />
}
