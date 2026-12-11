import type { HandoverResult, Ready } from '../../shared/api/types'
import { createStore, useStore } from '../../shared/hooks/store'

/** What a button of the workshop answered, kept while the page is open: the server does not keep it. */
interface SessionState {
  handover: HandoverResult | null
  /** What the check of this machine said last. */
  ready: Ready | null
}

export const sessionStore = createStore<SessionState>({ handover: null, ready: null })

export const useSession = <S,>(selector: (s: SessionState) => S): S => useStore(sessionStore, selector)
