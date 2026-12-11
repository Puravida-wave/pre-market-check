import { createContext, useContext } from 'react'
import { useMeta, type Person } from '../../api/meta'
import { findPerson } from './identity'

/** What the page holds of who is at it: the name said last, and the ways to change it. */
export interface WhoState {
  /** The name said last on this page. Empty before anyone said one: a name is never made up. */
  name: string
  setName: (name: string) => void
  /** Open the small form where a person says who they are. */
  sayWho: () => void
}

export const WhoContext = createContext<WhoState | null>(null)

/** Who is at this page, as they said. */
export interface Who extends WhoState {
  /** The saved person the name belongs to, or null: a name nobody saved may decide nothing. */
  me: Person | null
}

/** The name said last on this page, the saved person it belongs to, and the ways to change it. */
export function useWho(): Who {
  const state = useContext(WhoContext)
  if (state === null) throw new Error('useWho was called outside a WhoProvider: the page hands who is at it down from AppProviders.')
  const meta = useMeta()
  return { ...state, me: findPerson(meta.data?.people ?? null, state.name) }
}
