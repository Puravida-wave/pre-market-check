import type { Desk, DeskPerson, DeskRole } from '../api/types'
import { createStore, useStore } from '../lib/store'
import { lastName } from './name'

/** Who is working in this browser, and the roles of the desk. `me` is null until the person has said who they are at step 0. */
interface DeskState {
  desk: Desk | null
  me: DeskPerson | null
}

export const deskStore = createStore<DeskState>({ desk: null, me: null })

export const useDesk = <S,>(selector: (s: DeskState) => S): S => useStore(deskStore, selector)

/** The roles of the desk, as the server sends them (`GET /api/desk`). None until it has. */
export const rolesOf = (desk: Desk | null): Record<string, DeskRole> => desk?.roles ?? {}

/** A name as the desk keeps it: one entry for a name, however it is spelt. */
const sameName = (a: string, b: string): boolean => a.trim().replace(/\s+/g, ' ').toLowerCase() === b.trim().replace(/\s+/g, ' ').toLowerCase()

/** Take what the server says about the desk, and find this person in it by the name they typed last. */
export function takeDesk(desk: Desk): void {
  const typed = lastName()
  const me = typed.trim() ? desk.people.find((p) => sameName(p.name, typed)) ?? deskStore.get().me : deskStore.get().me
  deskStore.set({ desk, me })
}

/**
 * Whether this person may do something, by their role: true, false, or null when nobody has said who they are, so the server decides.
 * The server refuses a decision a role may not make, whatever this says.
 */
export function mayDo(state: DeskState, permission: string): boolean | null {
  if (!state.me) return null
  return rolesOf(state.desk)[state.me.role]?.may.includes(permission) ?? false
}

/** The labels of the roles that may do something, as the server lists them: "Execution trader" for deciding hold or trade. */
export const labelsThatMay = (desk: Desk | null, permission: string): string[] => Object.values(rolesOf(desk)).filter((r) => r.may.includes(permission)).map((r) => r.label)

export const roleLabel = (state: DeskState): string => (state.me ? rolesOf(state.desk)[state.me.role]?.label ?? state.me.role : '')
