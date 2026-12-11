import { useState } from 'react'
import { next } from '../../lib/counting'

/** Whether a form that asks for a name has its own place taken by the form where a person says who they are, and how often the person came back from it. */
export interface Named {
  /** The name the form of who you are starts from while it stands in the place of the form, or null while the form is in its own place. */
  saying: string | null
  /** Put the form where a person says who they are in the place of the form, starting from this name. */
  sayWho: (start: string) => void
  /** Come back to the form, whether the person said who they are or not. */
  back: () => void
  /** How many times the person has come back: what was typed before is then given up for the name that was said. */
  returns: number
}

/** The state of a form that asks for a name: in its own place, or giving it to the form where a person says who they are. It starts in its own place. */
export function useNamedForm(): Named {
  const [saying, setSaying] = useState<string | null>(null)
  const [returns, setReturns] = useState(0)
  return {
    saying,
    sayWho: setSaying,
    back: () => {
      setSaying(null)
      setReturns(next)
    },
    returns,
  }
}
