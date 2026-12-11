import { useMeta } from '../api/meta'
import { personMay, roleLine } from '../features/who/identity'
import { useWho } from '../features/who/useWho'

/** Whether the saved person may do this, and the one plain line that says who may and who they are saved as. */
export interface RoleSaid {
  allowed: boolean
  line: string
}

/**
 * The role, said plainly: whether the saved person at the page may do what takes this permission, and the line for where it is off ("Only the Execution
 * trader holds or trades London. You're saved as Engineer."). `does` finishes "Only the ...". The server decides again when the decision is sent.
 */
export function useRoleLine(permission: string, does: string): RoleSaid {
  const desk = { roles: useMeta().data?.roles ?? null }
  const { me } = useWho()
  return { allowed: personMay(desk, me, permission), line: roleLine(desk, me, permission, does) }
}
