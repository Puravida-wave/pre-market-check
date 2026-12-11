import { useMeta } from '../api/meta'
import { personMay, whyNotAllowed } from '../features/who/identity'
import { useWho } from '../features/who/useWho'

/** Whether the person at the page may decide this, and when not, the sentence that says who may and who the page thinks they are. */
export interface May {
  allowed: boolean
  why: string
}

/**
 * Whether the saved person at the page may do what takes this permission, by the roles the desk lists; `what` finishes "only the Execution trader may",
 * as in "decide hold or trade". The server decides again when the decision is sent.
 */
export function useMay(permission: string, what: string): May {
  const desk = { roles: useMeta().data?.roles ?? null }
  const { me } = useWho()
  return { allowed: personMay(desk, me, permission), why: whyNotAllowed(desk, me, permission, what) }
}
