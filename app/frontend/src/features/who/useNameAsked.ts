import { useState } from 'react'
import { useWho } from './useWho'

/** What was typed, and what it was typed against: the name the page held then, and how often the person had come back from saying who they are. */
interface Typed {
  text: string
  name: string
  returns: number
}

/**
 * The name a form asks for. It starts as the name said last, and it is what was typed until the name the page holds changes (the person said who they
 * are, in the form that stands in the place of this one) or the person comes back from saying so (`returns`): what was typed against the old name is then
 * given up, and the box shows the name said.
 */
export function useNameAsked(returns: number): { by: string; setBy: (text: string) => void } {
  const { name } = useWho()
  const [typed, setTyped] = useState<Typed | null>(null)
  const current = typed !== null && typed.name === name && typed.returns === returns
  return { by: current ? typed.text : name, setBy: (text) => setTyped({ text, name, returns }) }
}
