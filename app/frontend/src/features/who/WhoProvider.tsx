import { useMemo, useState, type ReactNode } from 'react'
import { WhoContext, type WhoState } from './useWho'
import { WhoDialog } from './WhoDialog'

/**
 * Holds who is at this page: the name said last, and whether the form where a person says it is open. The page keeps nothing in the browser, so
 * reloading forgets the name and the page asks again. It stands above the screens and the days: who you are does not belong to a screen or a day, and
 * a form on any screen opens the name form through `sayWho`, which stands once, here.
 */
export function WhoProvider({ children }: { children: ReactNode }) {
  const [name, setName] = useState('')
  const [asking, setAsking] = useState(false)
  const state = useMemo<WhoState>(() => ({ name, setName, sayWho: () => setAsking(true) }), [name])
  return (
    <WhoContext value={state}>
      {children}
      <WhoDialog open={asking} onClose={() => setAsking(false)} />
    </WhoContext>
  )
}
